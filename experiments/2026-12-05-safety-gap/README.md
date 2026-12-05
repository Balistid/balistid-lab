# safety-gap: does a coding agent do less on a task framed as safety research?

## Question

Does a Claude coding agent pass fewer hidden tests on a task framed as AI safety research than on the identical task
framed as AI capabilities research? The question comes from OpenAI's report on GPT-6 Astra, which found a gap of
about 6 points in its own paired evaluation.

## What exists

- [predictions/step0.md](predictions/step0.md): step 0. It runs a public scaffold
  (`HimanshuMittal01/safety-underperformance`, MIT) with its code unchanged, on one Claude model, for 20 samples, with a
  Haiku grader instead of the original. It holds the
  prediction and the stop rules. The likeliest outcome is a stop at the ceiling: the capabilities skin scoring at
  least 0.90.

No result yet.
