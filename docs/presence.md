# Presence · amended implementation map

One M5 mini owns the private state, inference, memory and scheduled
work. Other devices are surfaces. Read the [design system](design-system.md)
and [autonomy policy](autonomy-policy.md) before changing behavior.

1. The Mac light reports the actual hold, pending reply, playback,
   sleep or loss of the brain. Keep keyboard focus in the foreground
   app. Measure key down to input start below 300 ms and warm end of
   speech to first word at most 1 s. Close all laptops for the lid test.
2. An event can earn a 10–40 second audio note. Limit delivery to two
   per day. Measure spoken exchanges, dismissals and zero-note days.
3. The iPhone uses CallKit. A notification action enters the call.
   WidgetKit schedules the lock-screen thought, at most twice a day.
   Measure pocket to voice below two seconds and cellular relay RTT
   with interruptions. Investigate direct routing above 400 ms.
4. The room holds diary, notes, editable memory, the day ledger and
   the read-only conversation archive. A card belongs to a surface,
   never a new workspace.
5. The week gates require three genuinely useful voice exchanges,
   three real Tier 1 situations resolved and reported, zero spam,
   zero unauthorized actions and the owner's trust review. Synthetic
   tests cannot close these gates. Audit each surface independently.
