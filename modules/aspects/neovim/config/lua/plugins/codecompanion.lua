vim.notify "codecompanion override file loaded"

return {
  "olimorris/codecompanion.nvim",
  config = function()
    require("codecompanion").setup {
      adapters = {
        http = {
          llama = function()
            return require("codecompanion.adapters").extend("openai_compatible", {
              name = "llama",
              formatted_name = "llama.cpp",
              env = { url = "http://127.0.0.1:8080", api_key = "local" },
              schema = { model = { default = "qwen3-coder-30b" } },
            })
          end,
        },
      },
      interactions = {
        chat = { adapter = "llama" },
        inline = { adapter = "llama" },
      },
    }
  end,
}
