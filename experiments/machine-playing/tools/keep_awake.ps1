# Keeps Windows from sleeping while the machine-playing schedule runs; exits on its own.
param([int]$Seconds = 10800)
Add-Type -Namespace MP -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
# ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED (display-off idle triggers Modern Standby)
[MP.Power]::SetThreadExecutionState([uint32]2147483651) | Out-Null
Start-Sleep -Seconds $Seconds
[MP.Power]::SetThreadExecutionState([uint32]2147483648) | Out-Null
