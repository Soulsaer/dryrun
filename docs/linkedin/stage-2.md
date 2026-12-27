I tried two local models to answer a question for DryRun. When a quiz answer is wrong, should the teacher change the lesson, the question, or neither?

I used AI assistance to build a small Python evaluation with 12 labelled cases. Both a prompt classifier and a zero-shot NLI classifier scored 25%.

The confusion matrices told me more. One predicted “model error” every time. The other always chose “unclear wording”.

I’m keeping both results as baselines. I wouldn’t use either to recommend a lesson change.
