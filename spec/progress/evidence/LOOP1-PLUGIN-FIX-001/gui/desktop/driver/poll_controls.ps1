using namespace System.Windows.Automation
# Only operate on controls below the dedicated executable's own top-level window.
param([Parameter(Mandatory)][int]$Owner,[Parameter(Mandatory)][string]$Exe,
      [ValidateSet('send','choose','read')][string]$Action,[string]$Value)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$process=Get-Process -Id $Owner
if($process.Path -ne $Exe -or $process.MainWindowTitle -ne ('IM+ '+[char]0xb7+' PlugWorldIM')) {
    throw 'Unexpected test window'
}
$root=[AutomationElement]::FromHandle($process.MainWindowHandle)
if($root.Current.ProcessId -ne $Owner){throw 'Unexpected test process'}
function Get-Controls($kind) {
    $type=[ControlType]::$kind
    $cond=[PropertyCondition]::new([AutomationElement]::ControlTypeProperty,$type)
    $root.FindAll([TreeScope]::Descendants,$cond)
}
if($Action -eq 'send'){
    $edits=@(Get-Controls Edit | Where-Object {$_.Current.Name -eq 'Message'})
    if($edits.Count -ne 1 -or !$edits[0].Current.IsEnabled){throw 'Missing composer'}
    $field=[ValuePattern]$edits[0].GetCurrentPattern([ValuePattern]::Pattern)
    if($field.Current.Value){throw 'Unexpected draft'}
    $field.SetValue($Value)
    $deadline=[datetime]::UtcNow.AddSeconds(5)
    while($field.Current.Value -cne $Value){
        if([datetime]::UtcNow -ge $deadline){throw 'Draft mismatch'}
        Start-Sleep -Milliseconds 75
    }
    return
}
$buttons=@(Get-Controls Button)
$options=@($buttons | Where-Object {$_.Current.Name -match '0 votes$|1 vote$'})
if($Action -eq 'choose'){
    $choice=@($options | Where-Object {$_.Current.Name.StartsWith($Value)})
    if($choice.Count -ne 1 -or !$choice[0].Current.IsEnabled){throw 'Option not selectable'}
    $pattern=$null
    if($choice[0].TryGetCurrentPattern([InvokePattern]::Pattern,[ref]$pattern)){
        ([InvokePattern]$pattern).Invoke()
    } else {
        ([TogglePattern]$choice[0].GetCurrentPattern([TogglePattern]::Pattern)).Toggle()
    }
    return
}
# Scroll only the message history, leaving the preview and vote controls in place.
$rows=@($buttons | Where-Object {$_.Current.Name -eq 'Message details'})
if($rows.Count){
    $current=$rows[-1]
    do {
        $current=[TreeWalker]::ControlViewWalker.GetParent($current)
        if(!$current -or $current.Equals($root)){break}
        $pattern=$null
        if($current.TryGetCurrentPattern([ScrollPattern]::Pattern,[ref]$pattern)){
            $scroll=[ScrollPattern]$pattern
            if($scroll.Current.VerticallyScrollable){
                $scroll.SetScrollPercent([ScrollPattern]::NoScroll,100)
                break
            }
        }
    } while($true)
}
$runtime=@(Get-CimInstance Win32_Process -Filter "ParentProcessId=$Owner AND Name='msedgewebview2.exe'" |
    ForEach-Object {(Get-Item -LiteralPath $_.ExecutablePath).VersionInfo.ProductVersion} |
    Sort-Object -Unique)
if($runtime.Count -ne 1){throw 'Unexpected WebView2 runtime'}
@{
    runtime=$runtime[0]
    rows=$rows.Count
    options=@($options | ForEach-Object {@{name=$_.Current.Name;enabled=$_.Current.IsEnabled}})
    retry=@($buttons | Where-Object {$_.Current.Name -eq 'Retry original vote'}).Count
    confirm=@($buttons | Where-Object {$_.Current.Name -eq 'Confirm vote'}).Count
    labels=@(Get-Controls Text | ForEach-Object {$_.Current.Name} | Where-Object {
        $_ -match '^(Message poll|Group view|Revision|[0-9]+$|v?1\.0\.0|[0-9a-f]{64}$|Original version|Renderer reference|Trail journal|Morning walk|Echo|/echo|/poll|Poll|Choose|Selected|Your vote|Vote unconfirmed|Interactive view|[01] vote)' -or $_.Contains([char]0x5348)
    })
} | ConvertTo-Json -Depth 3 -Compress
