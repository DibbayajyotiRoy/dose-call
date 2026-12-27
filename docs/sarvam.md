# How Dose Call uses Sarvam

```mermaid
flowchart LR
  P[Prescription photo] -->|Document AI| S[Schedule]
  N[Your spoken note] -->|Dictate| K{Safe? Prism}
  K -->|yes| C
  S -->|dose time| C[Call]
  C -->|Voice Agents| R[Real phone]
  C -->|Saaras, Sarvam 105B, Bulbul| B[Browser]
  R --> A[Answer]
  B --> A
  A -->|Prism| U[Urgent, mood, intent]
  A -->|Translate| Y[Your message]
  A -->|Token Factory| W[Weekly summary]
```

Code for each: [README](../README.md#built-on-sarvam).

## What we learned

| We found | So we |
|---|---|
| A quick "yes" is not always true. In our test call, asking again got "I forgot". | Ask once more after a bare "yes". |
| Prism missed 0 of 10 emergencies. The chat model missed 1. | Check every answered call again with Prism. |
| Prism was no better than Sarvam 105B at running the conversation. | Kept 105B for that. |
| Voice Agents sends the result only after the call ends. | Have the agent tell our server when the talk starts, so the page can show "Talking". |
| On a Hindi call, English words come back in Hindi letters ("टुक इट"). | Let the model read meaning, not match words. If unsure, it asks again. |
| "I'll take it after food" was read as a question about food. | Added it to the instructions and tested again. |

Test details: [evals](evals/README.md).
