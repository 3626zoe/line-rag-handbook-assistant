# LINE RAG Handbook Assistant

**English** · [繁體中文](README.zh-TW.md)

Ask a question in Traditional Chinese on LINE and look up the answer in an English PDF. This local prototype searches the *Canadian Biosafety Handbook*, generates a Chinese response and appends the PDF viewer pages of the retrieved passages.

**My contribution.** I adapted a course lab to use OpenAI for answer generation, diagnosed a Windows FAISS index-loading failure, and verified the same question-answering flow first in PowerShell and then on a phone through LINE.

## A question from the demo

> 生物安全櫃多久要認證一次？  
> *How often should a biosafety cabinet be certified?*

In the original CLI run, the reply included a Chinese answer and the references **p.142, p.157, p.158, p.293**. The mobile test confirmed that LINE delivered an answer and its references to the conversation. The page list identifies the passages selected by retrieval. Readers can open those pages to check the answer.

## Architecture

![Data flow from PDF ingestion to a signed LINE webhook and a Chinese reply](docs/architecture.svg)

| Stage | What happens | Source |
| --- | --- | --- |
| Build once per document update | Read each PDF page, split it into passages of up to 1,000 characters with a target overlap of 150, and embed them with Voyage in batches of 32. Save the vectors, passage text and zero-based page IDs locally. | [Ingestion](ingest.py) · [Index storage](index_store.py) |
| Retrieve and generate | Embed the question with the same Voyage model. FAISS selects up to four passages. LangChain sends their text, page labels and the question to OpenAI. The formatter converts page IDs to one-based PDF viewer pages, removes duplicates and sorts the result. | [Answer pipeline](rag.py) · [Settings](config.yaml) |
| Deliver | LINE sends a text event through ngrok to FastAPI. The webhook verifies the signature, runs the pipeline and posts the reply through the LINE Reply API. The CLI executes the same pipeline directly. | [Webhook](app.py) · [CLI](ask.py) |

The application and index run locally. Voyage receives passage text during indexing and the question during retrieval. OpenAI receives the question and the selected context. If the model returns the configured no-answer phrase, the formatter omits page references.

## Integration and troubleshooting

| Problem | Fix | Result |
| --- | --- | --- |
| Retrieval reached generation, then Anthropic returned HTTP 401 with an invalid API key. | Switched the provider in the existing LangChain model configuration, installed the OpenAI integration and supplied an OpenAI API key. Kept Voyage embeddings and the existing retrieval flow. | The CLI returned a Chinese answer with page numbers. |
| On Windows, FAISS reported “Illegal byte sequence” when opening an absolute index path containing Chinese characters. | The original demo loaded the index by a relative path from the project directory. In this edition, Python opens the local file and passes index bytes to FAISS. | The original Windows demo proceeded past index loading. The revised byte-based path passed a separate offline round trip in a directory with Chinese characters. |
| A successful CLI response did not test LINE delivery. | Started Uvicorn, forwarded HTTPS traffic through ngrok, configured the channel credentials and webhook, then sent a real text message from LINE. | The phone received an answer and source pages. This verified the local prototype's complete messaging route. |

## Run locally on Windows

Use Python 3.11 and PowerShell in the directory containing this README. Obtain the English PDF from the [Public Health Agency of Canada](https://www.canada.ca/content/dam/phac-aspc/migration/cbsg-nldcb/cbh-gcb/assets/pdf/cbh-gcb-eng.pdf) and save it as `rawdata/cbh-gcb-eng.pdf`.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
New-Item -ItemType Directory -Force rawdata
~~~

Fill in the local `.env`. Indexing uses `VOYAGE_API_KEY`. CLI questions also use `OPENAI_API_KEY`. Verify that `llm_model` in `config.yaml` names a chat model available to your OpenAI API project.

~~~powershell
.\.venv\Scripts\python.exe ingest.py
.\.venv\Scripts\python.exe ask.py "生物安全櫃多久要認證一次？"
~~~

Build once for this edition. It stores a native FAISS index and JSON passage records together in `index/handbook.zip`. Rebuild when the document, chunking or embedding model changes. Older lab indexes used pickle. Generate the current archive from the PDF and only load indexes you built locally.

For LINE, set `LINE_CHANNEL_SECRET` and `LINE_CHANNEL_ACCESS_TOKEN` in `.env`. Start each command in its own terminal:

~~~powershell
# Terminal A
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8000
~~~

~~~powershell
# Terminal B, after authenticating the ngrok agent
ngrok http 8000
~~~

Set the channel's webhook to the current ngrok HTTPS address followed by `/callback`. Verify the URL, enable webhooks, and send the demo question from a phone. The local `GET /` health route checks that the server responds. A reply in LINE also exercises retrieval, generation and message delivery.

## Verification scope

- **Original prototype:** the CLI output was observed and the author confirmed receipt of a LINE answer with page references.
- **Public edition:** Python 3.11 dependencies installed. An offline smoke check used a three-page fixture PDF, real FAISS and test substitutes for Voyage, OpenAI and outbound LINE delivery. It exercised ingestion, Unicode file paths, retrieval, page formatting, the CLI, valid and invalid webhook signatures, and the generic error reply.
- **Remaining live check:** run the public edition with fresh credentials and send the demo question from LINE. Answer accuracy and concurrent-user performance have not been benchmarked.
