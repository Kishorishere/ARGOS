# Registers Windows scheduled tasks for the Argos brief (run once, as your user).
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_task_scheduler.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_task_scheduler.ps1 -Remove
#
# ArgosBrief        every 30 minutes: `run_brief.py --when auto` decides in New York time
#                   whether the pre-open (08:30-09:29 ET) or post-close (after 16:15 ET)
#                   brief is due, and sends each at most once per NYSE session. A fixed
#                   local schedule is therefore correct across US daylight-saving changes.
# ArgosWeeklyReview Saturdays 09:00 local: weekly review.
param([switch]$Remove)

$repo = Split-Path -Parent $PSScriptRoot
$python = (Get-Command python -ErrorAction Stop).Source
$names = @("ArgosBrief", "ArgosWeeklyReview")

foreach ($n in $names) {
    if (Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $n -Confirm:$false
    }
}
if ($Remove) { Write-Output "Removed Argos tasks."; exit 0 }

$brief = New-ScheduledTaskAction -Execute $python -Argument "scripts\run_brief.py --when auto" -WorkingDirectory $repo
$every30 = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 30)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
Register-ScheduledTask -TaskName "ArgosBrief" -Action $brief -Trigger $every30 -Settings $settings -Description "Argos pre-open / post-close brief (auto, NY time)" | Out-Null

$weekly = New-ScheduledTaskAction -Execute $python -Argument "scripts\run_brief.py --when weekly" -WorkingDirectory $repo
$sat = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At 9am
Register-ScheduledTask -TaskName "ArgosWeeklyReview" -Action $weekly -Trigger $sat -Settings $settings -Description "Argos weekly review" | Out-Null

Write-Output "Registered ArgosBrief (every 30 min, sends only when due in NY time) and ArgosWeeklyReview (Sat 09:00)."
Write-Output "Test now:  python scripts\run_brief.py --when now --dry-run"
