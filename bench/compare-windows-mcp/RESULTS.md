# EYRA vs Windows-MCP

Measured on 2026-12-31: EYRA 0.4.0 and Windows-MCP 0.9.1 (Python 3.14, telemetry off), Windows 10 Home 19045, 1366x768. Scripted steps, no LLM in the loop. Success is checked by the harness (window text or title), not by the tool's own answer.

| Task | EYRA success | Windows-MCP success | EYRA tokens | Windows-MCP tokens | EYRA tool time | Windows-MCP tool time |
|---|---|---|---|---|---|---|
| Fill a form | 5/5 | 5/5 | 219 | 1,063 | 0.17 s | 2.56 s |
| Type in Notepad | 5/5 | 5/5 | 263 | 659 | 0.09 s | 0.99 s |
| Open a Notepad menu | 5/5 | 5/5 | 433 | 1,403 | 0.21 s | 2.13 s |
| Find files in Explorer | 3/3 | 3/3 | 1,216 | 2,706 | 0.22 s | 0.64 s |
| Wait for a text to change | 3/3 | 3/3 | 151 | 2,048 | 2.79 s | 3.23 s |
| Web form in a freshly started Chrome | 5/5 | 3/5 | 430 | 1,012 | 0.53 s | 3.39 s |
| **Total** | | | **2,712** | **8,891** | | |

- EYRA is shown with its **default** options. Windows-MCP was run with its defaults and with `region` set to the target window; each cell shows whichever was better for it, and the tokens of other windows behind the target were not counted in region mode. For the web form that is the default mode; region mode finished 2/5.
- Tokens are tool output (chars/4) plus images (w*h/750). Tool descriptions are extra: about 2,570 tokens (EYRA, 16 tools) and 7,500 (Windows-MCP, 21 tools, which also cover files, processes, the registry and PowerShell).
- Medians. Success counts are for the variant shown. The form and web tasks were run with only one server alive.
- Static labels are in neither `Snapshot` nor `WaitFor` for the WinForms window, so Windows-MCP reads them from a screenshot; the harness assumes the model reads it perfectly.
- The lost web runs: after a click, Windows-MCP shows an on-screen "in control" frame for a while, and a Chrome started in that time exposed no page content to either tool. With Chrome already open this should matter less; that was not measured.
- Small samples on one PC. Dense GitHub page, one look: EYRA 1,039 tokens, Windows-MCP 1,875, a screenshot 994.

Reproduce: `EYRA_EXE=... WINDOWS_MCP_EXE=... python bench.py form-submit,web-form 5 eyra,eyra-lean` and then the same with `wmcp,wmcp-region`. Needs Pillow, Windows and Chrome; leave the mouse alone while it runs.
