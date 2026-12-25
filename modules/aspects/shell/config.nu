# nushell (aspects/shell). Live: new shells read it. The prompt is Starship (starship.toml next to
# this; its init is autoloaded from ~/.local/share/nushell/vendor/autoload). Colors are the
# terminal's 16, so they follow the palette. All settings: `config nu --doc | nu-highlight | less -R`.

$env.config.show_banner = false
$env.config.footer_mode = "auto"
$env.config.rm.always_trash = true

# Vim keys, like the rest of the desktop. Esc: normal mode; `i`, `a`: back to insert.
$env.config.edit_mode = "vi"
$env.config.cursor_shape.vi_insert = "line"
$env.config.cursor_shape.vi_normal = "block"
$env.PROMPT_INDICATOR_VI_INSERT = ""
$env.PROMPT_INDICATOR_VI_NORMAL = ""

# History in SQLite, shared between open shells as soon as a command runs.
$env.config.history.file_format = "sqlite"
$env.config.history.max_size = 100_000
$env.config.history.sync_on_enter = true
$env.config.history.isolation = false

# Completions: fuzzy, any case, with descriptions from external tools' man pages.
$env.config.completions.algorithm = "fuzzy"
$env.config.completions.case_sensitive = false
$env.config.completions.quick = true
$env.config.completions.partial = true
$env.config.completions.use_ls_colors = true

# Tables: thin lines, like the rest of the frame.
$env.config.table.mode = "light"
$env.config.table.index_mode = "auto"
$env.config.table.trim = { methodology: "truncating", truncating_suffix: "…" }

# Let foot jump between prompts (Ctrl+Shift+Z / X) and open new windows in the same directory.
$env.config.shell_integration.osc2 = true
$env.config.shell_integration.osc7 = true
$env.config.shell_integration.osc133 = true

alias vi = nvim
alias ll = ls -l
alias la = ls -la

# fetch: system info with the black hole turning beside it for a moment (aspects/ascii); any key
# stops it early. Not used at start for now. A nushell command, so fastfetch reports nu as the shell.
def fetch [] {
  ^fastfetch --config ~/.config/fastfetch/info.jsonc --pipe false | ^blackhole --fetch
}

# Every new terminal starts with fastfetch and the black hole's still frame (only in foot, and not
# in shells started from a shell).
if ($env.TERM? == "foot") and (is-terminal --stdout) and ($env.FETCHED? == null) {
  $env.FETCHED = "1"
  ^fastfetch
}
