---
type: Reference
---
# LLM confidence scores

This page is a reference on confidence scores for LLM output: the methods, what each one gets right and wrong, how shipped tools show a score, what agent research found, how calibration is measured, and what Claude exposes.

## Methods

Each method turns an answer into a number for how likely it is right.

| Method | Reads | Needs | Extra cost per answer |
| --- | --- | --- | --- |
| Token log-probabilities | The probability the model gave each output token. | An API that returns them. | None. |
| Verbalized confidence | A number the model states with its answer. | Nothing. | A few output tokens. |
| Self-evaluation, P(True) | The model's own rating that its proposed answer is correct. | A second prompt. | One call. |
| Sampling consistency | How far several sampled answers agree. | Several samples of the same prompt. | One call per sample. |
| Independent validation | A second agent re-checks each claim against the source. | One agent per claim. | One agent run per claim. |
| Conformal prediction | A set of answers with a coverage guarantee. | A labelled calibration set. | Sampling until the set is complete. |

## What each method gets right and wrong

- **Post-training hurts token calibration.** The pre-trained GPT-4 model was "highly calibrated", and "the post-training hurts calibration significantly" (Figure 8 of the [GPT-4 Technical Report](https://arxiv.org/abs/2303.08774)). RLHF also worsened the calibration of Llama-70B's log-probabilities ([Tian et al., EMNLP 2023](https://arxiv.org/abs/2305.14975)).
- **Verbalized confidence is overconfident and coarse.** The values fall mostly between 80 and 100 and are typically multiples of 5. CoT and self-probing prompts reduce the overconfidence only to some extent ([Xiong et al., ICLR 2024](https://arxiv.org/abs/2306.13063)).
- **After RLHF, verbalized confidence often beats token probabilities.** For ChatGPT, GPT-4 and Claude it was often better calibrated, often with a relative 50% lower ECE ([Tian et al., EMNLP 2023](https://arxiv.org/abs/2305.14975)). On post-2025 proprietary models used as judges it beat log-probabilities, and an overconfidence advisory plus self-debate improved calibration ([Hsiao, arXiv 2609.10996, 2026-09-10](https://arxiv.org/abs/2609.10996)).
- **Verbal confidence can be trained.** A fine-tuned GPT-3 stated calibrated confidence in words on the CalibratedMath tasks ([Lin, Hilton and Evans, TMLR 2022](https://arxiv.org/abs/2205.14334)).
- **Self-evaluation works in the right format.** Larger models are "well-calibrated on diverse multiple choice and true/false questions when they are provided in the right format". P(True) is the model's rating of its own proposed answer. P(IK) is a trained prediction that the model knows the answer, made before it answers ([Kadavath et al. 2022](https://arxiv.org/abs/2207.05221)).
- **Consistency predicts failure better than one stated number.** Agreement among sampled answers is more effective for failure prediction and calibration than verbalized confidence, and adding verbalized confidence to the aggregation does better still ([Xiong et al., ICLR 2024](https://arxiv.org/abs/2306.13063)). SelfCheckGPT flags hallucinated sentences from sampled answers, with no access to token probabilities ([Manakul et al., EMNLP 2023](https://arxiv.org/abs/2303.08896)). A majority vote over sampled reasoning paths beats one greedy answer ([Wang et al. 2022](https://arxiv.org/abs/2203.11171)).
- **Consistency misses a confident, repeated error.** Semantic entropy groups sampled answers by meaning ([Farquhar et al., Nature, June 2024](https://www.nature.com/articles/s41586-024-07421-0)). It does not catch cases where "the model has been trained into an incorrect style of reasoning or set of facts", and it costs about 10 times the compute of one answer ([OATML blog, 2024-06-19](https://oatml.cs.ox.ac.uk/blog/2024/06/19/detecting_hallucinations_2024.html)).
- **Conformal prediction gives a guarantee, not a score.** It calibrates a stopping rule for sampling and a filter for weak candidates, and the output set has distribution-free guarantees ([Quach et al., ICLR 2024](https://arxiv.org/abs/2306.10193)).

## How shipped tools show a score

| Tool | Scale | Shown | What the score does | Source |
| --- | --- | --- | --- | --- |
| Devin 2.1, Cognition, May 2025 | Green, yellow, red. | At session start, after the plan, and when it answers a question about the code. | Below green it asks clarifying questions and waits for approval of its plan. Green sessions had 2 times the likelihood of a merged PR of red ones. Linear and Jira issues can be scored without a session. | [Devin 2.1 release](https://cognition.com/blog/devin-2-1) |
| Greptile | 0-5 per pull request. | The PR summary. | Set from the severity and number of issues, the complexity of the change and the fit with codebase patterns. 5 is "Production ready", 0-1 is "Critical problems". | [Greptile docs](https://www.greptile.com/docs/code-review/first-pr-review) |
| Claude Code `code-review` plugin, Anthropic | 0-100 per issue, with anchors at 0, 25, 50, 75 and 100. | From 2025-10-24 to 2025-12-06. | Issues under 80 were dropped. Commit `9babb8dbbf` on 2025-12-06 replaced the score with one validation subagent per issue, and only validated issues stay. | [Command history](https://github.com/anthropics/claude-code/commits/main/plugins/code-review/commands/code-review.md) |
| Cleanlab TLM | 0-1 trustworthiness score per response. | An API call. | Scores a prompt and response pair from any LLM, or from a human. Options set the number of consistency samples and turn on self-reflection. | [TLM tutorial](https://help.cleanlab.ai/tlm/tutorials/tlm), [LlamaIndex options](https://developers.llamaindex.ai/python/examples/llm/cleanlab) |

## What agent research found

- **Evidence tools inflate confidence, verification tools ground it.** Web search made tool-use agents severely overconfident. Code interpreters ground reasoning through deterministic feedback ([Xuan et al., arXiv 2601.07264, 2026-01-12](https://arxiv.org/abs/2601.07264)).
- **Stated confidence separates right from wrong after long runs.** The accuracy of search agents was much higher at high stated confidence and near zero at low confidence. Retries guided by confidence reduced token use ([BrowseConf, arXiv 2510.23458, 2025-10-27](https://arxiv.org/abs/2510.23458)).
- **Models do not act on their stated confidence.** Under high error penalties, models "almost never abstain", even where abstaining is the optimal strategy ([RiskEval, arXiv 2601.07767, 2026-01-12](https://arxiv.org/abs/2601.07767)).

## Measuring calibration

Calibration asks whether stated confidence matches the observed hit rate.

| Measure | What it is | Reads as |
| --- | --- | --- |
| Brier score | The mean squared gap between the stated probability and the 0 or 1 outcome. | Lower is better. A proper scoring rule. |
| Expected calibration error (ECE) | Confidence bins, then the weighted mean gap between each bin's accuracy and its confidence. | Lower is better. Changes with the number of bins. |
| Reliability diagram | The accuracy of each bin plotted against its confidence. | Points below the diagonal are overconfident. |
| AUROC | Whether confidence separates right answers from wrong ones. | Discrimination, not calibration. |

Sources: [A Survey of Calibration Process for Black-Box LLMs](https://arxiv.org/abs/2412.12767), [Measuring Calibration in Deep Learning](https://arxiv.org/abs/1904.01685).

## What Claude exposes

- **The Messages API returns no token log-probabilities.** The [request body](https://platform.claude.com/docs/en/api/messages) has no such parameter. The `Message` type of [anthropic-sdk-python](https://github.com/anthropics/anthropic-sdk-python/blob/main/src/anthropic/types/message.py) holds `id`, `container`, `content`, `diagnostics`, `model`, `role`, `stop_details`, `stop_reason`, `stop_sequence`, `type` and `usage`, checked on 2026-10-21.
- **OpenAI's Chat Completions API does return them.** `logprobs` turns them on, and `top_logprobs` is "An integer between 0 and 20" ([openai-python](https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py)).
- **Claude Code transcripts hold none.** An assistant entry in `~/.claude/projects/<project>/<session>.jsonl` carries the `Message` fields above; no key holds a log-probability, checked over 141 assistant entries on 2026-10-21.
