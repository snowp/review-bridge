-- nvim side of review-bridge. t3-open (bin/t3-open) keeps one nvim per repo listening on a
-- socket and calls M.open() in it: a file in a repo with changes opens in Diffview with
-- that file selected and the cursor on the line; mode 'edit' (Leaf's `e`) opens it plainly.
-- Optional: Diffview (sindrets/diffview.nvim) for the diff view; without it files open plainly.
local M = {}

local function repo_root(path)
  local dir = vim.fn.isdirectory(path) == 1 and path or vim.fs.dirname(path)
  local out = vim.system({ 'git', '-C', dir, 'rev-parse', '--show-toplevel' }):wait()
  return out.code == 0 and vim.trim(out.stdout) or nil
end

local function goto_line(line, col)
  if not line then return end
  local last = vim.api.nvim_buf_line_count(0)
  pcall(vim.api.nvim_win_set_cursor, 0, { math.min(line, last), math.max((col or 1) - 1, 0) })
  vim.cmd('normal! zz')
end

local function edit(path, line, col)
  vim.cmd.edit(vim.fn.fnameescape(path))
  goto_line(line, col)
end

--- Find the open Diffview for `root` (any tab), or nil.
local function find_view(root)
  local ok, lib = pcall(require, 'diffview.lib')
  if not ok then return end
  for _, view in ipairs(lib.views) do
    local toplevel = view.adapter and view.adapter.ctx and view.adapter.ctx.toplevel
    if toplevel == root and view.files then return view end
  end
end

--- Select `rel` in `view` and move to the line. Calls on_missing() if the file
--- isn't part of the diff.
local function select_file(view, rel, line, col, on_missing)
  local async = require('diffview.async')
  async.void(function()
    for _, file in view.files:iter() do
      if file.path == rel then
        async.await(view:set_file(file, true, true))
        vim.schedule(function()
          local win = view.cur_layout:get_main_win()
          if win and win.id and vim.api.nvim_win_is_valid(win.id) then
            vim.api.nvim_set_current_win(win.id)
            goto_line(line, col)
          end
        end)
        return
      end
    end
    vim.schedule(on_missing)
  end)()
end

--- Wait (without blocking the UI) until the view has loaded its file list.
local function when_ready(view, cb, tries)
  tries = tries or 0
  if view.files and view.files:len() > 0 or tries > 50 then return cb() end
  vim.defer_fn(function() when_ready(view, cb, tries + 1) end, 60)
end

---@param path string absolute path from T3
---@param line? integer
---@param col? integer
---@param mode? string 'edit' opens the file plainly, without Diffview
function M.open(path, line, col, mode)
  path = vim.fs.normalize(path)
  local plain = mode == 'edit' or not pcall(require, 'diffview')
  local root = repo_root(path)

  if vim.fn.isdirectory(path) == 1 then
    -- T3's `mod+o` (editor.openFavorite) passes the thread's working directory:
    -- show the whole diff if there is one, otherwise browse the directory.
    local dirty = root
      and vim.system({ 'git', '-C', root, 'status', '--porcelain' }):wait().stdout ~= ''
    if dirty and not plain then
      local view = find_view(root)
      if view then
        vim.api.nvim_set_current_tabpage(view.tabpage)
        return vim.cmd('DiffviewRefresh')
      end
      vim.cmd.tcd(vim.fn.fnameescape(root))
      return vim.cmd('DiffviewOpen')
    end
    vim.cmd.tcd(vim.fn.fnameescape(path))
    return vim.cmd.edit(vim.fn.fnameescape(path)) -- oil
  end

  if not root or plain then return edit(path, line, col) end
  local rel = vim.fs.relpath(root, path) or path

  local function fallback()
    vim.cmd.tabnew()
    vim.cmd.tcd(vim.fn.fnameescape(root))
    edit(path, line, col)
  end

  local view = find_view(root)
  if view then
    vim.api.nvim_set_current_tabpage(view.tabpage)
    vim.cmd('DiffviewRefresh')
    -- Give the refresh a moment to pick up new changes from the agent.
    vim.defer_fn(function() select_file(view, rel, line, col, fallback) end, 250)
    return
  end

  vim.cmd.tcd(vim.fn.fnameescape(root))
  vim.cmd('DiffviewOpen')
  view = require('diffview.lib').get_current_view()
  if not view then return fallback() end
  when_ready(view, function() select_file(view, rel, line, col, fallback) end)
end

--- Called on startup when launched by t3-open (args passed via env vars, so
--- no shell/vimscript quoting is involved).
function M.open_from_env()
  local path = vim.env.REVIEW_BRIDGE_PATH
  if not path or path == '' then return end
  local start_tab = vim.api.nvim_get_current_tabpage()
  M.open(path, tonumber(vim.env.REVIEW_BRIDGE_LINE), tonumber(vim.env.REVIEW_BRIDGE_COL), vim.env.REVIEW_BRIDGE_MODE)
  -- Drop the empty startup tab (dashboard) if the diff opened in a new one.
  if start_tab ~= vim.api.nvim_get_current_tabpage() and vim.api.nvim_tabpage_is_valid(start_tab) then
    vim.cmd.tabclose(vim.api.nvim_tabpage_get_number(start_tab))
  end
  -- Child processes (terminals, lazygit) shouldn't think they came from T3.
  vim.env.REVIEW_BRIDGE_PATH, vim.env.REVIEW_BRIDGE_LINE, vim.env.REVIEW_BRIDGE_COL, vim.env.REVIEW_BRIDGE_MODE = nil, nil, nil, nil
end

return M
