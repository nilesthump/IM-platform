using namespace System.Windows.Automation
param([Parameter(Mandatory)][int]$Owner,[Parameter(Mandatory)][string]$Exe,[Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ChatWindow {
    [StructLayout(LayoutKind.Sequential)] public struct Rect {public int left,top,right,bottom;}
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h,out Rect bounds);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
    [DllImport("user32.dll")] public static extern bool PostThreadMessage(uint thread,uint msg,IntPtr w,IntPtr l);
    [DllImport("user32.dll")] static extern IntPtr FindWindowEx(IntPtr parent,IntPtr previous,string cls,string name);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    public static int Guests(IntPtr parent) {
        var p=IntPtr.Zero; int count=0;
        while((p=FindWindowEx(parent,p,"Static",null))!=IntPtr.Zero) if(IsWindowVisible(p))count++;
        return count;
    }
}
'@
[void][ChatWindow]::SetProcessDPIAware()
function Get-OwnedWindow {
    $p=Get-Process -Id $Owner
    if($p.Path -ne $Exe){throw "Application path mismatch"}
    $hw=$p.MainWindowHandle
    if($hw -eq [IntPtr]::Zero){return}
    [uint32]$actual=0
    $thread=[ChatWindow]::GetWindowThreadProcessId($hw,[ref]$actual)
    if($actual -ne $Owner -or !$thread -or $p.MainWindowTitle -ne ("IM+ "+[char]0xb7+" PlugWorldIM")){throw "Unexpected window"}
    return $hw
}
function Get-Matching($kind,$name) {
    $type=[ControlType]::$kind
    $cond=[PropertyCondition]::new([AutomationElement]::ControlTypeProperty,$type)
    if($name) {
        $cond=[AndCondition]::new($cond,[PropertyCondition]::new([AutomationElement]::NameProperty,[string]$name))
    }
    $root.FindAll([TreeScope]::Descendants,$cond)
}
function Find-Control($kind,$name,$index=0,$limit=18) {
    $deadline=[datetime]::UtcNow.AddSeconds($limit)
    do {
        $found=@(Get-Matching $kind $name)
        if($found.Count -gt $index -and $found[$index].Current.IsEnabled){return $found[$index]}
        Start-Sleep -Milliseconds 70
    }while([datetime]::UtcNow -lt $deadline)
    $labels=@(Get-Matching Button '' | ForEach-Object {$_.Current.Name})
    $states=@(Get-Matching Text '' | ForEach-Object {$_.Current.Name} | Where-Object {$_ -match '^(Inactive|Custom|Paused|Could not|Revision|Declarative|Loading|Verifying|Sign in|[a-z]+-|[A-Z][^ ]+ (unavailable|failed))'})
    throw ("Missing $kind $name. Buttons " + ($labels -join ',') + " states " + ($states -join ','))
}
function Invoke-Control($target) {
    $pattern=$null
    if ($target.TryGetCurrentPattern([InvokePattern]::Pattern,[ref]$pattern)){([InvokePattern]$pattern).Invoke()}
    elseif ($target.TryGetCurrentPattern([TogglePattern]::Pattern,[ref]$pattern)){([TogglePattern]$pattern).Toggle()}
    elseif ($target.TryGetCurrentPattern([ExpandCollapsePattern]::Pattern,[ref]$pattern)){
        $expand=[ExpandCollapsePattern]$pattern
        if($expand.Current.ExpandCollapseState -eq [ExpandCollapseState]::Expanded){$expand.Collapse()}
        else {$expand.Expand()}
    }
    else {throw ('Button unavailable: '+$target.Current.Name+' '+($target.GetSupportedPatterns().ProgrammaticName -join ','))}
}
function Save-Frame($label) {
    if($label -notmatch '^[a-z0-9-]+$'){throw 'Invalid output name'}
    $path=Join-Path $Folder ($label+'.png')
    if(Test-Path -LiteralPath $path){throw 'Capture already present'}
    $r=New-Object ChatWindow+Rect
    if(-not [ChatWindow]::GetWindowRect($hwnd,[ref]$r)){throw 'GetWindowRect'}
    $bmp=[Drawing.Bitmap]::new($r.right-$r.left,$r.bottom-$r.top)
    try {
        $g=[Drawing.Graphics]::FromImage($bmp)
        $dc=$g.GetHdc()
        try {if(-not [ChatWindow]::PrintWindow($hwnd,$dc,2)){throw 'PrintWindow'}}
        finally {$g.ReleaseHdc($dc); $g.Dispose()}
        $bmp.Save($path,[Drawing.Imaging.ImageFormat]::Png)
        return @($bmp.Width,$bmp.Height)
    } finally {$bmp.Dispose()}
}
$end=[datetime]::UtcNow.AddSeconds(25)
do {
    $hwnd=Get-OwnedWindow
    if($hwnd){break}
    Start-Sleep -Milliseconds 100
}while([datetime]::UtcNow -lt $end)
if(!$hwnd){throw 'No main window'}
$root=[AutomationElement]::FromHandle($hwnd)
[Console]::WriteLine("READY")
try { while($null -ne ($line=[Console]::ReadLine())){
    $q=$line | ConvertFrom-Json
    if($hwnd -ne (Get-OwnedWindow)){throw 'Main window changed'}
    $answer=@{ok=$true}
    switch($q.action) {
        'inspect' {
            Start-Sleep -Milliseconds 3400
            $answer.size=Save-Frame 'diagnostic'
            $answer.nodes=@($root.FindAll([TreeScope]::Descendants,[Condition]::TrueCondition) | Select-Object -First 35 | ForEach-Object {$_.Current.ControlType.ProgrammaticName+':'+$_.Current.Name})
        }
        'login' {
            foreach($field in 'Username','Password'){
                $edit=Find-Control Edit $field
                $value=[ValuePattern]$edit.GetCurrentPattern([ValuePattern]::Pattern)
                $value.SetValue($q.$field)
            }
            Invoke-Control (Find-Control Button 'Sign in')
        }
        'press' {Invoke-Control (Find-Control Button $q.name ([int]$q.index))}
        'group' {
            $null=Find-Control Text Online
            $deadline=[datetime]::UtcNow.AddSeconds(20)
            do {
                $groups=@(Get-Matching Button '' | Where-Object {$_.Current.Name.Contains($q.name)})
                if($groups.Count -eq 1){break}
                Start-Sleep -Milliseconds 180
            }while([datetime]::UtcNow -lt $deadline)
            if($groups.Count -ne 1){throw ('Group missing or ambiguous. Controls '+((Get-Matching Button '').Current.Name -join ','))}
            Invoke-Control $groups[0]
        }
        'sliders' {
            foreach($i in 0,1){
                $slider=Find-Control Slider '' $i
                $range=[RangeValuePattern]$slider.GetCurrentPattern([RangeValuePattern]::Pattern)
                if([Math]::Abs($range.Current.Minimum-@(14,0.8)[$i]) -gt 0.001){throw 'Unexpected range'}
                $range.SetValue([double]$q.values[$i])
                Start-Sleep -Milliseconds 360
            }
        }
        'until' {$null=Find-Control $q.type $q.name}
        'capture' {
            $kind=if($q.name -eq 'Follow group'){'Button'}else{'Text'}
            $null=Find-Control $kind $q.name
            if(!$q.fast){Start-Sleep -Milliseconds 430}
            $answer.size=Save-Frame $q.label
            $answer.guest=[ChatWindow]::Guests($hwnd)
            if(!$q.fast){
                $lines=@(Get-Matching Text '' | ForEach-Object {$_.Current.Name})
                if($kind -eq 'Text' -and $q.name -notin $lines){throw 'State lost while capturing'}
                $answer.labels=@($lines | Where-Object {$_ -match '^(Revision|Trail journal|Morning walk|Field notes|See you by the river|70000000-|Original version|Renderer reference|v1\.2\.0|[0-4]$|[0-4] |.*renderer.*|.*isolation-.*|.*navigation.*)'})
            }
            $answer.utc=[DateTime]::UtcNow.ToString('o')
        }
        default {throw 'Unexpected command'}
    }
    [Console]::WriteLine(($answer | ConvertTo-Json -Compress -Depth 4))
}
} finally {
    if($hwnd -eq (Get-OwnedWindow)) {
        if(@(Get-Matching Button 'Settings').Count -gt 0) {
            Invoke-Control (Find-Control Button 'Settings')
            Invoke-Control (Find-Control Button 'Sign out')
            $null=Find-Control Edit 'Username'
        }
        $end=[datetime]::UtcNow.AddSeconds(13)
        while(@(Get-ChildItem -LiteralPath $env:TEMP -Directory -Filter "im-surface-$Owner-*").Count -gt 0 -and [datetime]::UtcNow -lt $end) {
            Start-Sleep -Milliseconds 160
        }
        [uint32]$processId=0
        $threadId=[ChatWindow]::GetWindowThreadProcessId($hwnd,[ref]$processId)
        if($processId -ne $Owner -or !$threadId){throw 'Unexpected PID'}
        if(-not [ChatWindow]::PostThreadMessage($threadId,18,[IntPtr]::Zero,[IntPtr]::Zero)){throw 'WM_QUIT failed'}
    }
}
