param([string]$Title, [int]$DoneAfterMs = 0)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$f = New-Object System.Windows.Forms.Form
$f.Text = $Title; $f.Size = New-Object System.Drawing.Size(600, 360)
$f.StartPosition = "Manual"; $f.Location = New-Object System.Drawing.Point(80, 80)
function P($x, $y) { New-Object System.Drawing.Point($x, $y) }
function Z($x, $y) { New-Object System.Drawing.Size($x, $y) }
$lbl = New-Object System.Windows.Forms.Label; $lbl.Text = "Status: Ready"; $lbl.Location = P 20 20; $lbl.Size = Z 520 32
$tb = New-Object System.Windows.Forms.TextBox; $tb.AccessibleName = "Query Input"; $tb.Location = P 20 68; $tb.Size = Z 320 30
$chk = New-Object System.Windows.Forms.CheckBox; $chk.Text = "Enable Sync"; $chk.Location = P 20 112; $chk.Size = Z 220 30
$btn = New-Object System.Windows.Forms.Button; $btn.Text = "Run Action"; $btn.Location = P 20 160; $btn.Size = Z 160 40
$btn.Add_Click({ $lbl.Text = "Updated:" + $tb.Text + ":" + $chk.Checked })
$f.Controls.AddRange(@($lbl, $tb, $chk, $btn))
if ($DoneAfterMs) { $d = New-Object System.Windows.Forms.Timer; $d.Interval = $DoneAfterMs; $d.Add_Tick({ $lbl.Text = "Status: Done"; $d.Stop() }); $d.Start() }
$k = New-Object System.Windows.Forms.Timer; $k.Interval = 45000; $k.Add_Tick({ $f.Close() }); $k.Start()
$f.Add_Shown({ $f.Activate() })
[System.Windows.Forms.Application]::Run($f)
