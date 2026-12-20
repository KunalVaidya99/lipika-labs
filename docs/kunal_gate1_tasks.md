> **No longer needed (decision D2, 2026-12-20).** The lab now writes these examples itself, inside CI. Kept for reference: if Kunal ever writes his own, the same files are used instead.

# Two jobs for Kunal before Gate 1

Both go into **private** Hugging Face datasets in the `lipika-labs` org. Do them on huggingface.co while
signed in. Never paste their contents into chat or the repo: the agent must not see the hidden tests.

## 1. Romanised Hinglish queries (decision R1, option C), about 1.5 hours

1. Open https://huggingface.co/datasets/lipika-labs/reranker-hidden/tree/main and download `hinglish_sheet.csv` (120 rows).
2. Each row has a Hindi question (`hindi_query`) and a passage that answers it (`answer_passage`).
3. In `your_query`, type the question the way a person would type it in a phone search box, in Roman letters.
   Hinglish, short forms and spelling mix-ups are fine and welcome ("dilli metro kitne baje band hoti h").
   Don't translate word for word. Ask it your own way.
4. In `still_answers`, write `yes` if the passage still answers your version, otherwise `no`.
5. Skip any row you don't like by leaving `your_query` empty. About 100 good rows is the aim.
6. Upload the file back to the same dataset as **`hinglish_sheet_filled.csv`** (Files and versions → Add file → Upload).
7. Tell the agent "sheet uploaded". It runs `hidden-hinglish` with `step=merge`, which skips bad rows and reports only counts.

## 2. PII contexts (decision P3), about 1 hour

1. Make a CSV with three columns: `context`, `lang`, `notes`. Write about 50 rows.
2. `context` is a short realistic message (WhatsApp, form, email, support chat, bank SMS) with **slots**
   where personal data would go:
   `{PERSON} {ADDRESS} {PHONE} {EMAIL} {AADHAAR} {PAN} {GSTIN} {IFSC} {UPI_ID} {VEHICLE_REG} {DATE_OF_BIRTH} {BANK_ACCOUNT} {VOTER_ID}`
   Use look-alikes that are NOT personal data, so models get tested on false alarms:
   `{NOT_AADHAAR} {NOT_PAN} {NOT_GSTIN}` (e.g. "Order no. {NOT_PAN} ship ho gaya").
   Write about 5 rows with no slot at all (ordinary messages with numbers, dates, prices).
3. `lang`: `hi` (Devanagari), `en`, or `hi-Latn` (romanised Hindi/Hinglish). Aim for about a third of each.
4. Never write a real value. Write only the slot; CI fills in invented values (6 different fills per row → about 300 test messages).
5. Create the private dataset **`lipika-labs/pii-hidden`** on huggingface.co (New → Dataset → Private) and upload the file as **`pii_contexts.csv`**.
6. Tell the agent "contexts uploaded". It runs `hidden-pii`, which reports only counts.

Examples of the style (do not reuse these; they are public now):
- `hi-Latn`: `Bhai mera UPI {UPI_ID} hai, 500 bhej de. Aur {PERSON} ka number {PHONE} hai`
- `hi`: `आवेदक का नाम {PERSON}, पता {ADDRESS}, आधार संख्या {AADHAAR}`
- `en`: `Please update KYC: PAN {PAN}, DOB {DATE_OF_BIRTH}. Ref no. {NOT_AADHAAR}`
