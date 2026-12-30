# LedgerCove recording guide

Aim for 4 minutes 30 seconds. Use only the synthetic 2025 Demo household. Refresh the app, enlarge the browser text if needed and keep terminals, personal records and credentials off screen. Have the [architecture diagram](Steward-Architecture.png) and [example report](Example-Review.pdf) open in separate tabs.

| Time | Show | Suggested narration |
| --- | --- | --- |
| 0:00–0:30 | Dashboard | “I built LedgerCove to help a household check the numbers behind its tax records. This demo uses 1,512 synthetic transactions. Income less spending leaves $24,600.” |
| 0:30–1:05 | Ask Cove | Ask “How much interest did I earn?” Show both sources. “A calculator combines $850 and $600 from the two forms. That gives us $1,450. Now we need to check whether the bank postings agree.” |
| 1:05–1:45 | AI Steward → New review | Select Annual review and Ollama. Enter “Check bank interest first and investigate discrepancies.” Click Start review. While it runs, show the architecture. “LangGraph coordinates the review. The model chooses permitted reads, MCP tools gather facts and Python checks the amounts in cents.” |
| 1:45–2:25 | Activity and evidence | Point to Union Bank. “The form shows $600, but two postings total $550. The other bank matches. This $50 gap triggers a search for supporting evidence.” Show the provider actually displayed. |
| 2:25–3:15 | Approvals | Refresh, reopen AI Steward and select the pending run. “The checkpoint preserved this decision.” Uncheck the largest debit, keep the bank item, enter “Verify Union Bank posting” and click Approve selected. Explain that the issue stays open for review. |
| 3:15–3:55 | Agent Lab and MCP tools | Inspect timing and any fallback. Run get_financial_summary. “The model can recommend a follow-up. Rules preserve a discrepancy even if a model call fails. The write tool checks for approval.” |
| 3:55–4:30 | Reports → Download PDF | Show the decision and findings. “I used Codex to build the interface, integrate Pinecone and test partial approvals. An unanswered interest question led to a calculator across forms. The review now catches a mismatch that a correct total alone would miss.” |

If the model is unavailable, identify the fallback on screen. If showing the saved example instead of a live result, say so. Finish before five minutes.
