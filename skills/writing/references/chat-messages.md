# Writing a chat message

How a message to a person in a team chat reads: a thread reply, an answer to someone's questions, a status post. A chat reader reads on a phone, between other work, so the message is short enough to read in one pass. The checklist still runs over it.

- **Answer only what was asked.** One numbered line per question, in the asker's order. No restated question, no background they did not ask for.
- **Lead each answer with the answer.** `Yes`, `No`, or the fact. Then at most one sentence on what it means for them.
- **Name an exception only when it changes what the reader does.** One sentence.
- **Use the reader's words for things.** The field, rule or event name they used, in code format. No file path, line number, function or class name unless the reader works in that code and asked where.
- **An answer to why something happened ends at the cause and its evidence.** No fix option, no `if <they> want`, no `I'd start with`; offer fixes to the user in chat, and only when asked.
- **"Don't mention X" drops X whole: the idea, its numbers and any rewording, in a PR body or a ticket too.** When leaving X out makes the text misleading, ask the user and wait for their yes before it is sent.
- **Leave out how you found it.** No "I read the code", no list of files checked. A claim below its bar stays out of the message entirely: it goes in the reply to the user, named unconfirmed, never as a hedge in the chat.
- **"Draft a message to that thread" means a draft saved in that thread**, through the chat tool's own draft call (`slack_send_message_draft` in Slack), never sent: the ask is the yes, and the user sends it. "Draft it here" means in this chat.
- **Open with the answer, never a greeting or the reader's name, and stop after the last answer.** A next step names who does it. No sign-off, no offer of more help, no summary.
