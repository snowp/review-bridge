-- Launched by review-bridge's t3-open: open what it asked for once nvim is up.
if vim.env.REVIEW_BRIDGE_PATH then
  vim.api.nvim_create_autocmd('VimEnter', {
    once = true,
    callback = function() vim.schedule(require('review_bridge').open_from_env) end,
  })
end
