# Stage 3 · Finding lesson passages by meaning

Try asking “Where do banana skins go?” None of the words “banana” or “skins” appear in the [garden lesson](../examples/lessons/garden.txt). The first result was the paragraph about fruit peels and compost. Its cosine score was 0.412. That number describes a geometric relationship between two vectors. It does not mean a 41.2% chance of being right.

## Trace a search

Start with the [README commands](../README.md) and follow one result through the code.

1. [Extraction](../app/rag/extraction.py) reads bounded input. UTF-8 Markdown and plain text become one logical page. pypdf reads each PDF page in sequence. We keep the original page number even when earlier pages are empty. Check the output carefully for PDFs with multiple columns or tables. File limits reduce resource use but cannot prevent every compressed PDF from using large amounts of memory.
2. [Chunking](../app/rag/chunking.py) separates paragraphs, carries forward simple Markdown headings and recursively splits oversized blocks near the middle. A paragraph can therefore be quoted from the extracted page. We include heading tokens when checking the model's 256-token limit. This parser does not implement every Markdown construct. There is no overlap, so a fact split across two chunks may require both.
3. [Embeddings](../app/rag/embeddings.py) runs all-MiniLM-L6-v2 locally. The same pinned encoder maps each query and passage to 384 numbers. Normalization makes each vector length one. The text stays on the machine. Hugging Face may check for model files unless you set HF_HUB_OFFLINE=1 after caching.
4. [Retrieval](../app/rag/retrieval.py) multiplies corresponding vector entries, adds the products and sorts by decreasing score. With normalized vectors this dot product equals cosine similarity. Every query gets a nearest neighbour even when the lesson lacks an answer. Stage 4 needs a separate check for sufficient evidence.
5. Duplicate review compares bodies without headings. Case folding and collapsing whitespace catch repeated text. Other pairs with cosine similarity of at least 0.85 are candidates for human review. This starting threshold is a heuristic. “Do open” and “Do not open” can be very close. Nothing is deleted.

We rebuild vectors in memory for each invocation. With n chunks there are n(n-1)/2 distinct duplicate pairs. The 500-chunk cap keeps that affordable for these examples. Chroma persistence comes later.

## Read the benchmark

[Ten queries](../app/evals/queries.json) each identify a target by filename and the beginning of a paragraph. [The evaluator](../app/evals/search.py) finds the target index before scoring. It sends only the questions to the query encoder. Recall@K here counts questions whose single target appears within the first K results, divided by all ten questions.

Eight targets ranked first. Two ranked second. That makes Recall@1 equal to 80% and Recall@3 equal to 100%. These results apply to the sample lessons. A different corpus may perform differently. CI replays stored similarities to test ranking. Rerun live inference after changing the encoder or lesson wording.

## Python from PHP

| Python | PHP comparison |
|---|---|
| `Path` and `path.open("rb")` | A path object plus fopen in binary mode |
| `with` | Automatic cleanup like fclose in finally |
| `yield from split(...)` | PHP yield from forwards values from a nested generator |
| `Callable[[str], bool]` | A callback receiving a string and returning a boolean |
| `enumerate(texts, 1)` | foreach with an explicit one-based counter |

## Interview practice

1. **Why split a lesson?** Long inputs may be truncated. Smaller passages make retrieval more specific and evidence easier to locate.
2. **Why use one embedding model for both sides?** It maps questions and paragraphs to a shared coordinate system. Two unrelated models can produce equally sized vectors with incompatible meanings.
3. **Why normalize?** It removes length from the comparison and makes the dot product equal cosine similarity.
4. **What is the trade-off in increasing K?** More passages can recover missed evidence but also increase distraction, latency and prompt tokens.
5. **Can a high score prove a duplicate?** No. Similar text can disagree about dates, numbers or negation. A teacher must review it.

## Exercise

Add a --min-score option to the CLI. Filter results below that score, print a clear message when none remain, and test the boundary where a score exactly equals the threshold. Run the banana query before choosing any default.

## Official reading

[MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Sentence Transformers API](https://sbert.net/docs/package_reference/sentence_transformer/model.html) · [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)
