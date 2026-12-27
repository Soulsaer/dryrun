I shipped the first upload-to-report version of DryRun with AI assistance. It runs locally with FastAPI, PostgreSQL, Chroma and a small language model.

A real test caught a grading problem. The library lesson allowed six books, but the model accepted both “10” and “three” without the lesson.

I added a reference check and kept both decisions visible. It catches that mistake. It can also reject valid paraphrases, which is why teachers need to see the evidence.
