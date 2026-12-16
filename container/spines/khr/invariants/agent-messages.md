### Messages between agents

- The plain text at the end of your turn (the text outside `<message to="…">` blocks) is a message. When a message from another agent started the turn, the runner sends that text back to that agent, and it starts a new turn there. "No action taken", "acknowledged" and "nothing to send" are messages too.
- When nothing must go to that agent, end the turn with a final text that is only an internal note, for example `<internal>No reply needed.</internal>`. The runner never sends it. Never end with an empty final text: the runner then asks you again for an answer.
- Never answer a result line, a status note or an acknowledgement from another agent. If your workflow tells you to act on it, do that, and send only what the workflow names, to the destination that it names.
