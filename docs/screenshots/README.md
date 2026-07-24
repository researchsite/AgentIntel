# Screenshots

Screenshots of the AgentIntel UI with live data. Take these manually by running the app and using the demo queries.

## How to take them

1. Start everything: `.\start_all.ps1`
2. Open `http://localhost:3000` in your browser (Chrome/Edge, full screen)
3. For each screenshot below, paste the query, click **Run Swarm**, wait ~41 seconds

## Recommended shots

| File | Query | Tab |
|---|---|---|
| `home.png` | *(empty state, just loaded)* | — |
| `swarm_running.png` | What documentation should OpenAI improve? | Trace (while running) |
| `results_overview.png` | What documentation should OpenAI improve? | Trace (after complete) |
| `recommendations.png` | If you were OpenAI's docs team, what are the top 5 content improvements? | Recommendations |
| `gaps.png` | What content is OpenAI missing compared to competitors? | Gaps |
| `knowledge_graph.png` | Which framework has the best MCP documentation? | Knowledge Graph |
| `evolution.png` | *(run 3+ times with Loop checkbox)* | Evolution |

## Screenshot tool (Windows)
```powershell
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap($screen.Width, $screen.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($screen.Location, [System.Drawing.Point]::Empty, $screen.Size)
$bmp.Save(".\docs\screenshots\your_name.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
```
