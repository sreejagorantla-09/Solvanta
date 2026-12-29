# Five-minute Solvanta demo

Before the interview, follow [local setup](RELEASE.md). Use the privacy-enabled backend for AI features and start the frontend. Prepare separate browser profiles for the three roles so signing in to one does not replace another session. Use synthetic records only. Have the [saved report](PHASE13.md) open. This walkthrough can run without changing a ticket.

| Time | Show | Say |
|---|---|---|
| 0:00–0:35 | [Homepage](http://localhost:5173/) in a signed-out window | “A customer needs a fix that fits their particular device. The support agent needs to see why the fix applies.” |
| 0:35–1:15 | Customer → My tickets → a prepared crash ticket | “The first message gives us the error code. The follow-up tells us clearing the cache already failed. Both matter.” |
| 1:15–2:00 | Agent → Assigned to me → the same ticket | “Here I can check the priority and category, review earlier replies and see whether the case needs specialist help.” |
| 2:00–3:10 | Agent → Retrieval Lab → Hybrid. Paste the example below and search. Expand Explain ranking and View evidence. | “Meaning helps find paraphrases. The exact error code and Android version help separate similar symptoms. I check the source before using it.” |
| 3:10–4:10 | Show a prepared private draft or the [decision flow](diagrams/rag.md) | “A validated action limits what the model can suggest. If the evidence is weak, I can ask for more details or escalate. A draft still needs the appropriate delivery decision.” |
| 4:10–5:00 | Admin → RAG evaluation → Latest local report | “With metadata, average recall in the first five results reached 93.33% on 80 answerable synthetic queries. The system also correctly returned nothing in 18 of 20 no-match cases. I would next test incomplete tickets.” |

**Retrieval Lab example**

> ConnectHub 2.4 on Android 14 closes at launch ERR_504

Look for HIST-0048 on the original processed fixture. This is a separate search demonstration. Never present a ConnectHub result as a verified TaskFlow fix. If the index has changed, discuss the actual evidence shown.

**Fallback.** If Supabase is unreachable, show the [homepage](screenshots/home.png), [sign-in screen](screenshots/login.png), [workflow](diagrams/rag.md) and [recorded results](PHASE13.md). Identify the replay as a walkthrough. Avoid opening secrets, API tokens or real customer messages during screen sharing.
