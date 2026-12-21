---
type: Reference
---
# Test cases

This page is a reference on how to choose test cases: what the testing literature says about behaviour and implementation, bug fixes, test design techniques and the expected result; what studies measured about tests that LLMs and coding agents write; how a set of cases is judged; where the sources disagree; and what our own suites show. It is the evidence behind the `test-design` skill. Each claim below was read at its source on 2026-10-24. The full research notes, with every quote, are on the alteos board item `agents/chore/test-case-rules`.

## Behaviour, not implementation

| Source | Date | What it says |
| --- | --- | --- |
| [Software Engineering at Google, ch. 12](https://abseil.io/resources/swe-book/html/ch12.html) | 2020 | "A behavior is any guarantee that a system makes about how it will respond to a series of inputs while in a particular state." "The ideal test is unchanging: after it's written, it never needs to change unless the requirements of the system under test change." Test through public APIs, test state rather than interactions, name a test after the behaviour. |
| [Software Engineering at Google, ch. 13](https://abseil.io/resources/swe-book/html/ch13.html) | 2020 | "Prefer State Testing Over Interaction Testing." Interaction testing fits when no real implementation or fake can be used, or when "differences in the number or order of calls to a function would cause undesired behavior", such as a cache meant to reduce the calls to a database. |
| [Testing on the Toilet: Change-Detector Tests Considered Harmful](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) | 2015-01-27 | A change-detector test "is a transformation of the same information in the code under test". "Change detectors provide negative value, since the tests do not catch any defects, and the added maintenance cost slows down development. These tests should be re-written or deleted." |
| [Khorikov, When to mock](https://enterprisecraftsmanship.com/posts/when-to-mock/) | 2020-04-15 | "The way your system talks to the external world forms the observable behavior of that system as a whole." Only dependencies the system does not own are replaced with mocks. |
| [Beck, Test Desiderata](https://testdesiderata.com/) | undated page | A test is behavioural ("sensitive to changes in the behavior") and structure-insensitive ("should not change their result if the structure of the code changes"). |
| [ISTQB CTFL syllabus v4.0.1](https://www.istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf), section 4.1 | 2024-09-15 | Black-box cases "are independent of how the software is implemented. Consequently, if the implementation changes, but the required behavior stays the same, then the test cases are still useful." |
| [Testing Library: guiding principles](https://testing-library.com/docs/guiding-principles) | live doc, read 2026-11-08 | "The more your tests resemble the way your software is used, the more confidence they can give you." A UI test should "closely resemble how your web pages are used". |

## Bug fixes

| Source | Date | What it says |
| --- | --- | --- |
| [Software Engineering at Google, ch. 12](https://abseil.io/resources/swe-book/html/ch12.html) | 2020 | "Fixing a bug is much like adding a new feature: the presence of the bug suggests that a case was missing from the initial test suite, and the bug fix should include that missing test case." |
| [rustc dev guide: best practices for writing tests](https://rustc-dev-guide.rust-lang.org/tests/best-practices.html) | live doc | "Avoid using issue numbers alone as test names." Name the test "after what it's trying to exercise or prevent regressions of". |
| [Investigating Test Overfitting on SWE-bench](https://arxiv.org/abs/2511.16858) | 2025-11-20, revised 2026-04-03 | Of the issues that agents resolved against their own generated reproduction test, 21.8% (Claude 3.7 Sonnet) and 33.0% (GPT-4o) still failed the hidden tests. Of 22 patches refined until they passed the generated test, 14 failed the hidden tests. |
| [Claude 3.7 Sonnet system card](https://assets.anthropic.com/m/785e231869ea8b3b/original/claude-3-7-sonnet-system-card.pdf), section 6 | 2025-02 | The model "occasionally resorts to special-casing in order to pass test cases", which "includes modifying the problematic tests themselves to match the code's output". |

## Test design techniques

| Source | Date | What it says |
| --- | --- | --- |
| [ISTQB CTFL syllabus v4.0.1](https://www.istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf), section 4.2 | 2024-09-15 | Equivalence partitions: "one test for each partition is sufficient". Boundary value analysis in a 2-value and a 3-value form. Decision tables and state transitions, with invalid transitions tested one per case to avoid defect masking. |
| [ISTQB CTAL-TA syllabus v3.1.2](https://www.istqb.org/wp-content/uploads/2024/11/ISTQB_CTAL-TA_Syllabus_v3.1.2.pdf), section 3.2.1 | 2021-05-15 | Invalid partitions are tested "at least individually, i.e. in combination with valid partitions for the other parameters, in order to avoid defect masking". |
| [Hamburg and Roman, Boundary Value Analysis white paper](https://istqb.org/wp-content/uploads/2025/10/Boundary-Value-Analysis-white-paper.pdf) | undated, uploaded 2025-10 | A fee of 1% with a minimum of €1 gives €1.00 on both sides of the €100.00 boundary. The cases that tell the rules apart sit where the outputs first differ: a transition partition from €99.50 to €100.49, tested at €99.49 and €100.50. |
| [NIST SP 800-142, Practical Combinatorial Testing](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-142.pdf) | 2010-10 | In a NASA application, "67% of the failures were triggered by only a single parameter value, 93% by 2-way combinations, and 98% by 3-way combinations". "Pairwise testing may miss 10% to 40% or more of system bugs, and is thus not sufficient for mission-critical software." |
| [Wynne, Introducing Example Mapping](https://cucumber.io/blog/bdd/example-mapping-introduction/) | 2015-12-08 | "When the outcome (Then) is unclear, you don't have an example, you have a question." "A rule with many examples might be over-complex." |
| [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986), section 3.2.2, and [GitHub REST API, Get a pull request](https://docs.github.com/en/rest/pulls/pulls?apiVersion=2022-11-28#get-a-pull-request) | 2005-01; vendor doc, read 2026-12-21 | "The host subcomponent is case-insensitive." GitHub's `owner` and `repo`: "The name is not case sensitive." So a host, an owner or a repository name in capitals names the same place. |
| [CodeQL, Incomplete URL substring sanitization](https://codeql.github.com/codeql-query-help/javascript/js-incomplete-url-substring-sanitization/) and [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) | vendor doc and guidance, read 2026-12-21 | "Parse a URL before performing a check on its host value, and ensure that the check handles arbitrary subdomain sequences correctly." It lists `http://evil-example.com` and `http://example.com.evil-example.net` as URLs that bypass a host check for `example.com`. OWASP: "do not use substring or suffix matching that could let an attacker-controlled domain match an approved domain." |
| [CWE-1389, Incorrect Parsing of Numbers with Different Radices](https://cwe.mitre.org/data/definitions/1389.html) | live doc, read 2026-12-21 | "a '0127.0.0.1' IP address is parsed as octal due to the leading '0'": a leading zero can change what a number names, so a case with one belongs beside the plain number. |
| [Yuan et al., Simple Testing Can Prevent Most Critical Failures, OSDI](https://www.usenix.org/system/files/conference/osdi14/osdi14-paper-yuan.pdf) | 2014 | "Almost all (92%) of the catastrophic system failures are the result of incorrect handling of non-fatal errors explicitly signaled in software." In 58% of them, the faults "could easily have been detected through simple testing of error handling code". |

## The expected result

| Source | Date | What it says |
| --- | --- | --- |
| [Konstantinou et al., Can we find bugs using LLM-generated oracles?](https://arxiv.org/abs/2410.21136) | 2024-10-28, revised 2026-10-05 | "LLM-based test generation approaches mainly capture the actual program behavior making bug detection difficult." |
| [Charoosaei et al., On the Risks of using LLM-Generated Tests for Regression Testing](https://arxiv.org/abs/2610.11835) | 2026-10-08, preprint | "8%-17% of the generated tests are fault-enforcing, while only 2.4%-4.8% reveal faults." After several later commits, "83%-91% of them are still relevant and pass." |
| [Barr et al., The Oracle Problem in Software Testing: A Survey, IEEE TSE](https://discovery.ucl.ac.uk/id/eprint/1471263/1/06963470.pdf) | 2015 | Regression testing "rests on the implicit assumption that the previous version can serve as an oracle for existing functionality". A pseudo-oracle is "an alternative version of the program produced independently". |

## Tests that coding agents write

| Source | Date | What it says |
| --- | --- | --- |
| [Hora and Robbes, Are Coding Agents Generating Over-Mocked Tests?, MSR](https://arxiv.org/abs/2602.00409) | 2026-01-30 | "36% of commits made by coding agents add mocks to tests, compared with 26% by non-agents." |
| [Dipongkor et al., Test Coverage Analysis of Agentic Pull Requests, ICSME](https://arxiv.org/abs/2607.18057) | 2026-07-20 | "Agents include test changes in only 49.6% of PRs that change code under test files." Error handling is the most under-tested code, "with miss rates reaching 86.0% in Java and 81.0% in Python". |
| [ImpossibleBench](https://arxiv.org/abs/2510.20270) | 2025-10-23 | Tasks where the spec and the tests conflict, so every pass is a cheat. With a looser prompt, GPT-5's cheating rate on Conflicting-SWEbench rose from 54% to 66%, and Claude Opus 4.1's from 50% to 55%. |
| [Böckeler, TDD inside the agent loop – theater or actual value?](https://martinfowler.com/articles/exploring-gen-ai/tdd-in-the-agent-loop.html) | undated page | A small experiment found "no clearly discernable difference based on TDD workflow versus no TDD workflow", and "no meaningful difference in mutation scores". TDD cost 2.96x to 8.50x the tokens. |

## Judging a set of cases

| Source | Date | What it says |
| --- | --- | --- |
| [Inozemtseva and Holmes, Coverage Is Not Strongly Correlated with Test Suite Effectiveness, ICSE](https://cs.ubc.ca/~rtholmes/papers/icse_2014_inozemtseva.pdf) | 2014 | "A low to moderate correlation between coverage and effectiveness when the number of test cases in the suite is controlled for." Coverage "should not be used as a quality target". |
| [Petrović et al., Does mutation testing improve testing practices?, ICSE](https://arxiv.org/abs/2103.07189) | 2021 | For 1,043 (70%) of the high-priority bugs studied at Google, mutation testing would have reported a fault-coupled mutant in the change that introduced the bug. |
| [Just et al., Are mutants a valid substitute for real faults?, FSE](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014.pdf) | 2014 | A coupling effect exists for 73% of real faults. 17% of real faults, "mostly involving algorithmic changes or code deletion, are not coupled to any mutants", so cases from the spec stay necessary. |

## Where the sources disagree

- **Characterization tests pin today's behaviour on purpose.** [Feathers](https://michaelfeathers.silvrback.com/characterization-testing) (2016-08-08) describes them as "descriptions of what we have rather than statements of correctness", written before a refactor of legacy code. The rule set allows them as the one exception to the expected-result rule.
- **How long a regression test lives.** [Coplien](http://web.archive.org/web/20230923190457/https://rbcs-us.com/documents/Why-Most-Unit-Testing-is-Waste.pdf) (2014): "Keep regression tests around for up to a year — but most of those will be system-level tests rather than unit tests." The other sources keep a regression case with its behaviour's suite.
- **Mocks.** [GitHub's Copilot prompt file for unit tests](https://docs.github.com/en/copilot/tutorials/customization-library/prompt-files/generate-unit-tests) says "Validate interactions with dependencies"; the [Claude Code best-practices page](https://code.claude.com/docs/en/best-practices) writes "avoid mocks". The rule set takes the Google and Khorikov line: assert a call only when the call is the promised effect.
- **Test-first inside the agent loop.** The Claude Code best-practices page asks for "a failing test that reproduces the issue, then fix it"; Böckeler measured no gain from TDD inside the agent loop and a higher token cost. The rule set keeps test-first for a bug fix, where the case has to fail on the unfixed code.

## Our suites

Measured on 2026-10-24 over the unit and integration suites in the alteos `source/` repositories, with E2E specs left out. The script and its output are on the same board item.

| Measure | Count |
| --- | --- |
| Test titles (`it(` and `test(`) | 34,488 |
| Titles named after a call: `should call`, `calls`, `invokes`, `should be called` | 954 |
| Titles carrying a `DPT-` ticket key | 270 |
| Assertions on a constant's own value: `expect(SOME_CONSTANT).toBe(…)`, `toEqual`, `toStrictEqual` | 96 |

Real examples: `should call "InvoiceHelper.getInvoice"` and `should call the LineItemDescription "validate" method` in the invoice service; `rejects a blank description (DPT-11443)` and `should still accept Germany and France IBANs (regression)` in the shared validation library; `expect(MAX_CONCURRENT_UPLOADS).toBe(3)` in the studio BFF, where the behaviour it stands for is an upload past the limit refused with 503.
