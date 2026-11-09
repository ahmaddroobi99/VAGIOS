# M8.1 part 2: human acceptance

Status: **MANUAL-PENDING**. Automated fixtures exercise these transitions, but do not confirm the microphone,
speakers, real Firefox Bridge, accessibility tree or desktop. Record the spoken reply, observed effect and result
in TESTLOG after each check. Use disposable local content. No application was restarted for this change.

Prerequisite: finish review/integration and approve a live test session. The owner closes the current Voice OS
instance through its Quit control, then starts the integrated checkout with `./voice-os`, or the preserved
worktree using `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` from that directory.
The worktree shares the existing environment; it does not need another `.venv`. No package installation,
model download, service or setting change is needed by this slice. Existing Bridge pairing requires its own
documented human steps; do not bypass a browser prompt.

1. In an unsaved disposable editor document, request `save the file`, then change to another window before
   `approve`. Expect refusal and no save in the replacement window. Repeat with a fresh request on the intended
   window and confirm its normal save behavior.
2. Open two Firefox tabs with the same title. Request a consequential action on a disposable local test page,
   switch tabs, then say `approve submit`. Expect refusal and zero submissions. Record whether Bridge was paired;
   without Bridge, identical-title tab identity is not available.
3. Review a disposable local form, request submission, and change a field before approval. Expect refusal and
   zero submissions. A fresh request must show the new content. Do not use a real purchase, message or application.
4. Open two approved projects with a file of the same name. Request a file in one project. Confirm the intended
   workspace receives it; an unchanged already-open title can remain unconfirmed because cursor position cannot
   be verified from that title alone.
5. Request `go back` while VS Code is foreground. Expect a Firefox-target refusal and no navigation in either
   application. Check an ordinary fresh `go back` in Firefox separately.
6. Request a multi-step plan containing `fill the form` or the actor's fix loop. Expect preflight refusal naming
   the unsupported step, with no earlier step executed. Test the direct command separately if desired.
7. Window process ids (review, 2026-11-08). A window step of tier 1 or higher is bound to its window's process,
   read from `_NET_WM_PID` (`xdotool getwindowpid`). A window without one is refused with "I could not check the
   window's process identity, so I did nothing." For Firefox, VS Code, Mousepad, the file manager and a
   terminal, run `xprop _NET_WM_PID` in a terminal and click the window. Expect `_NET_WM_PID(CARDINAL) = <number>`.
   Then say one harmless tier-1 action in each window (`zoom in`, then `reset zoom`). Record any app that
   reports no pid or is refused.

Known limit (review, 2026-11-08): tier 3 for an installer or archive result needs the Bridge. Only the Bridge reports
a result's exact link (`pagecontrol.bind_pick_result`, DuckDuckGo results). Without it a pick is tier 1. A result
whose screen-read address line shows the extension (`.deb`, `.zip` and the like) is refused when it runs. One whose
address line does not show it is clicked at tier 1. When checking downloads, record whether the Bridge was
paired. Without it, a missing approve submit is this known limit, not a pass.

Existing Phase 7 microphone/Stop, Bridge, end-to-end browser and live coding-agent acceptance remains pending;
see `PHASE7_MICROPHONE_ACCEPTANCE.md` and the current STATUS. This checklist does not authorize those actions.
