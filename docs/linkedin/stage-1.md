How much does a follow-up question cost when a chatbot keeps its history?

I built a terminal chat for DryRun with AI assistance. It streams replies, summarizes older turns and includes those extra calls in the usage estimate.

One detail surprised me. A stream can deliver token counts after the last visible word. I tested that case through the Groq Python SDK with simulated HTTP responses. Live model testing is still pending.
