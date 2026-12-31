# SwitchLoupe Community Edition | Windows PowerShell 5.1, STA
param([switch]$SmokeTest)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$navy = '#091F33'
$green = '#006B61'
$paper = '#F0F5F8'
$muted = '#436174'
$rootDir = $PSScriptRoot
$runRoot = Join-Path $env:LOCALAPPDATA 'SwitchLoupe-Community\runs'
$script:exitCode = 0
$script:jobProcess = $null

function Get-UiColor($value) { [Drawing.ColorTranslator]::FromHtml($value) }
function New-UiForm($title,$height) {
    $win = [Windows.Forms.Form]::new()
    $win.Text = $title
    $win.Icon = [Drawing.Icon]::new((Join-Path $rootDir 'assets\switchloupe.ico'))
    $win.StartPosition = 'CenterScreen'
    $win.AutoScaleDimensions = [Drawing.SizeF]::new(96,96)
    $win.AutoScaleMode = 'Dpi'
    $win.Font = [Drawing.Font]::new('Yu Gothic UI',10)
    $win.ClientSize = [Drawing.Size]::new(770,$height)
    $win.FormBorderStyle = 'FixedDialog'
    $win.MaximizeBox = $false
    $win.BackColor = Get-UiColor $paper
    $win.AutoScroll = $true
    $win.SuspendLayout()
    return $win
}
function New-UiElement($container,$kind,$caption,$x,$y,$width,$height,$bg,$fg,$size=10,$bold=$false) {
    $widget = switch ($kind) {
        'text' { [Windows.Forms.TextBox]::new() }
        'button' { [Windows.Forms.Button]::new() }
        'card' { [Windows.Forms.Panel]::new() }
        'label' { [Windows.Forms.Label]::new() }
    }
    $widget.SetBounds($x,$y,$width,$height)
    $widget.Text = $caption
    $widget.BackColor = Get-UiColor $bg
    $widget.ForeColor = Get-UiColor $fg
    $style = if ($bold) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }
    $widget.Font = [Drawing.Font]::new('Yu Gothic UI',$size,$style)
    if ($kind -eq 'button') {
        $widget.FlatStyle = 'Flat'
        $widget.FlatAppearance.BorderSize = 0
        $widget.Cursor = [Windows.Forms.Cursors]::Hand
    }
    if ($kind -eq 'label') { $widget.TextAlign = 'MiddleLeft'; $widget.UseMnemonic = $false }
    $container.Controls.Add($widget)
    return $widget
}
function Show-Issue($message) {
    if ($SmokeTest) {
        [Console]::Error.WriteLine([string]$message)
        $script:exitCode = 1
        $main.Close()
    } else {
        [void][Windows.Forms.MessageBox]::Show($main,[string]$message,'SwitchLoupe','OK','Warning')
    }
}
$main = New-UiForm 'SwitchLoupe Community Edition 1.0 Beta 5.1' 570
$banner = New-UiElement $main card '' 0 0 770 92 $navy 'White'
$mark = [Windows.Forms.PictureBox]::new()
$mark.SetBounds(20,12,68,68)
$mark.SizeMode = 'Zoom'
$mark.Image = [Drawing.Image]::FromFile((Join-Path $rootDir 'assets\mark.png'))
$banner.Controls.Add($mark)
$null = New-UiElement $banner label 'SwitchLoupe' 99 8 355 46 $navy 'White' 23 $true
$null = New-UiElement $banner label 'COMMUNITY EDITION   /   1.0 BETA 5.1' 101 53 390 25 $navy '#8CE0D1' 10 $true
$null = New-UiElement $banner label 'LAN9645x  /  KSZ' 512 19 242 30 $navy 'White' 12 $true
$null = New-UiElement $banner label '個人開発・非公式    /    BSD-3-Clause' 513 49 241 25 $navy '#C0D6E6' 10
$targetBox = New-UiElement $main card '' 24 110 722 158 'White' $navy
$null = New-UiElement $targetBox label '01    Linux ホストを診断' 18 11 350 30 'White' $navy 13 $true
$null = New-UiElement $targetBox label 'SSH 接続先' 19 50 104 36 'White' $muted 10 $true
$address = New-UiElement $targetBox text '' 126 52 350 32 'White' $navy 12
$address.AccessibleName = 'SSH 接続先'
$diagnose = New-UiElement $targetBox button 'スイッチを診断' 496 46 204 42 $green 'White' 11 $true
$null = New-UiElement $targetBox label '例  user@host  または登録済みの SSH 別名。事前に OpenSSH で接続を確認してください。' 18 92 694 27 'White' $muted 10
$null = New-UiElement $targetBox label '実機未検証。基板上は LAN9645x が SPI、対応 KSZ は SPI または I²C。' 18 118 694 27 'White' $muted 10
$offline = New-UiElement $main card '' 24 282 722 77 'White' $navy
$demo = New-UiElement $offline button 'オフラインデモ' 252 17 170 42 '#DFF4EF' $green 10 $true
$compare = New-UiElement $offline button '2 件のスナップショットを比較' 435 17 265 42 '#E5EFF6' $navy 10 $true
$resultBox = New-UiElement $main card '' 24 373 722 146 'White' $navy
$null = New-UiElement $resultBox label '02    今回の結果' 18 9 180 30 'White' $navy 13 $true
$status = New-UiElement $resultBox label '診断またはデモを選んでください。' 212 11 490 29 'White' $green 10 $true
$status.AutoEllipsis = $true
$view = New-UiElement $resultBox button '詳細レポート' 20 53 174 40 $navy 'White' 10 $true
$share = New-UiElement $resultBox button 'FAE 向け資料を確認して保存' 206 53 289 40 $green 'White' 10 $true
$folder = New-UiElement $resultBox button '保存先を開く' 507 53 193 40 '#E5EFF6' $navy 10 $true
$null = New-UiElement $resultBox label '詳細レポートや元の記録は社内保管用です。共有前に必ず内容を確認してください。' 18 101 690 30 'White' $muted 10
$helpButton = New-UiElement $main button '必要機材と配線' 580 526 162 33 '#DFF4EF' $green 10 $true
$benchHelp = New-UiElement $main button 'KSZ9477 評価' 423 526 149 33 '#DFF4EF' $green 10 $true
$benchHelp.Add_Click({ Open-LocalDocument (Join-Path $rootDir 'KSZ9477.html') })
$helpButton.Add_Click({ Open-LocalDocument (Join-Path $rootDir 'Hardware.html') })
$null = New-UiElement $main label '保存先    %LOCALAPPDATA%\SwitchLoupe-Community\runs' 27 524 393 33 $paper $muted 9
$view.Enabled = $false
$share.Enabled = $false
$folder.Enabled = $false
$clock = [Windows.Forms.Timer]::new()
$clock.Interval = 350

function Open-LocalDocument([string]$item) {
    $launch = [Diagnostics.ProcessStartInfo]::new()
    $launch.UseShellExecute = $true
    $launch.FileName = $item
    [void][Diagnostics.Process]::Start($launch)
}
function Select-Snapshot([string]$title) {
    $dlg = [Windows.Forms.OpenFileDialog]::new()
    $dlg.Title = $title
    $dlg.Filter = 'SwitchLoupe snapshot (*.json)|*.json'
    $dlg.RestoreDirectory = $true
    if ([IO.Directory]::Exists($runRoot)) { $dlg.InitialDirectory = $runRoot }
    try { if ($dlg.ShowDialog($main) -eq 'OK') { return $dlg.FileName } }
    finally { $dlg.Dispose() }
}
function Set-Available([bool]$enabled) {
    foreach ($widget in @($address,$diagnose,$demo,$compare,$loadReport)) {
        $widget.Enabled = $enabled
    }
}
function Start-Collection([string[]]$tokens) {
    if ($null -ne $script:jobProcess) { return }
    $view.Enabled = $false
    $share.Enabled = $false
    $folder.Enabled = $false
    try {
        [void][IO.Directory]::CreateDirectory($runRoot)
        $stamp = [DateTime]::Now.ToString('yyyyMMdd-HHmmss-fff')
        $script:runPath = Join-Path $runRoot ($stamp + '-' + [Guid]::NewGuid().ToString('N').Substring(0,6))
        $start = [Diagnostics.ProcessStartInfo]::new()
        if (-not $env:CE_PYTHON) { throw 'Start.cmd から起動してください。' }
        $start.FileName = $env:CE_PYTHON
        $start.WorkingDirectory = $rootDir
        $start.UseShellExecute = $false
        $start.CreateNoWindow = $true
        $start.RedirectStandardOutput = $true
        $start.RedirectStandardError = $true
        $start.StandardOutputEncoding = [Text.Encoding]::UTF8
        $start.StandardErrorEncoding = [Text.Encoding]::UTF8
        $arguments = @('-I','-S','-B','-X','utf8','launch.py') + $tokens + @('--out',$script:runPath)
        if ($env:CE_SELECTOR -eq '-3') { $arguments = @('-3') + $arguments }
        # No shell. Only host aliases, absolute file paths or fixed tokens.
        $encoded = foreach ($part in $arguments) {
            if ([string]::IsNullOrEmpty($part) -or $part -match '["\x00-\x1f]|\\$') { throw '引数に使用できない文字があります。' }
            '"' + $part + '"'
        }
        $start.Arguments = $encoded -join ' '
        $script:mode = $tokens[0]
        $script:started = [Diagnostics.Stopwatch]::StartNew()
        $script:jobProcess = [Diagnostics.Process]::Start($start)
        $script:stdoutTask = $script:jobProcess.StandardOutput.ReadToEndAsync()
        $script:stderrTask = $script:jobProcess.StandardError.ReadToEndAsync()
        Set-Available $false
        $clock.Start()
        $status.Text = '診断を開始しています…'
    } catch {
        $script:jobProcess = $null
        Set-Available $true
        $status.Text = '開始できません。ZIP をすべて展開してください。'
        Show-Issue $_.Exception.Message
    }
}
$clock.Add_Tick({
    $p = $script:jobProcess
    if ($null -eq $p) { return }
    if (-not $p.HasExited -or -not $script:stdoutTask.IsCompleted -or -not $script:stderrTask.IsCompleted) {
        $status.Text = '処理中    ' + [int]$script:started.Elapsed.TotalSeconds + ' 秒'
        return
    }
    $clock.Stop()
    $script:jobProcess = $null
    Set-Available $true
    try {
        $rc = $p.ExitCode
        $msg = $script:stderrTask.Result.Trim()
        $outText = $script:stdoutTask.Result.Trim()
        $folder.Enabled = [IO.Directory]::Exists($script:runPath)
        $script:htmlPath = Join-Path $script:runPath 'report.html'
        $script:faePath = Join-Path $script:runPath 'FAE.html'
        if (($rc -notin @(0,3)) -or (-not [IO.File]::Exists($script:htmlPath))) {
            if (-not $msg) { $msg = $outText }
            if ($msg.Length -gt 1300) { $msg = $msg.Substring($msg.Length - 1300) }
            throw ("処理が停止しました (exit $rc)。" + [Environment]::NewLine + $msg)
        }
        $view.Enabled = $true
        $share.Enabled = [IO.File]::Exists($script:faePath)
        $status.Text = if ($rc -eq 3) { '一部未確認。詳細レポートで不足項目を確認してください。' }
            elseif ($script:mode -eq 'demo') { 'DEMO   模擬データ。実機の評価ではありません。' }
            else { 'レポート作成完了。判定は詳細で確認してください。' }
        if ($SmokeTest) {
            if (($rc -ne 0) -or (-not $share.Enabled)) { throw 'デモの出力を確認できません。' }
            [Console]::WriteLine('PASS SwitchLoupe GUI demo: ' + $script:runPath)
            $main.Close()
        } else { Open-LocalDocument $script:htmlPath }
    } catch {
        $status.Text = '詳細を確認してください。'
        Show-Issue $_.Exception.Message
    } finally { $p.Dispose() }
})
$loadReport = New-UiElement $offline button '保存した記録を開く' 20 17 218 42 '#E5EFF6' $navy 10 $true
$loadReport.BringToFront()
$loadReport.Add_Click({
    try {
        $file = Select-Snapshot '保存した snapshot.json を選択'
        if ($file) { Start-Collection @('report',$file) }
    } catch { Show-Issue $_.Exception.Message }
})
$demo.Add_Click({ Start-Collection @('demo','--model','KSZ9477') })
$diagnose.Add_Click({
    $name = $address.Text.Trim()
    if ($name -notmatch '^(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9_.-]*$') {
        Show-Issue 'SSH 接続先に user@host または登録済みの SSH 別名を入力してください。'
        return
    }
    Start-Collection @('diagnose','--ssh',$name)
})
$compare.Add_Click({
    try {
        $old = Select-Snapshot '1 / 2    基準の snapshot.json を選択'
        if (-not $old) { return }
        $new = Select-Snapshot '2 / 2    比較先の snapshot.json を選択'
        if (-not $new) { return }
        if ($old -eq $new) { throw '比較する記録を 2 件選んでください。' }
        Start-Collection @('diff',$old,$new)
    } catch { Show-Issue $_.Exception.Message }
})
$view.Add_Click({ try { Open-LocalDocument $script:htmlPath } catch { Show-Issue $_.Exception.Message } })
$folder.Add_Click({ try { Open-LocalDocument $script:runPath } catch { Show-Issue $_.Exception.Message } })
$share.Add_Click({
    $save = [Windows.Forms.SaveFileDialog]::new()
    try {
        $bytes = [IO.File]::ReadAllBytes($script:faePath)
        Open-LocalDocument $script:faePath
        $answer = [Windows.Forms.MessageBox]::Show($main,"ブラウザーで FAE.html の内容を確認してください。共有可能な内容ですか？`r`n「はい」でコピーを保存します。送信は行いません。",'FAE 向け資料の確認','YesNo','Question','Button2')
        if ($answer -ne 'Yes') { return }
        $save.Filter = 'HTML (*.html)|*.html'
        $save.FileName = 'SwitchLoupe-FAE-' + [DateTime]::Now.ToString('yyyyMMdd-HHmmss') + '.html'
        $save.RestoreDirectory = $true
        if ($save.ShowDialog($main) -eq 'OK') {
            if ([IO.Path]::GetExtension($save.FileName) -ne '.html') { throw '拡張子は .html を指定してください。' }
            $dest = [IO.File]::Open($save.FileName,'CreateNew','Write','None')
            try { $dest.Write($bytes,0,$bytes.Length) } finally { $dest.Dispose() }
            $status.Text = 'FAE 向け資料を保存しました。送信は行っていません。'
        }
    } catch { Show-Issue $_.Exception.Message }
    finally { $save.Dispose() }
})
$main.Add_FormClosing({
    if ($null -ne $script:jobProcess) {
        $_.Cancel = $true
        $status.Text = '処理の終了後に閉じてください。'
    }
})
$main.Add_Shown({ if ($SmokeTest) { Start-Collection @('demo','--model','KSZ9477') } })
$main.ResumeLayout($true)
try { [void]$main.ShowDialog() } finally { $clock.Dispose(); $main.Dispose() }
exit $script:exitCode
