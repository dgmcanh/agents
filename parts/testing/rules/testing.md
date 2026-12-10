# Test design and the manual test run every change passes before hand-back

- **Write the test first**, its cases chosen with the **`test-design` skill**, then load the **`manual-test` skill** before you hand any code change back: a manual run of the change and of the features it could break is mandatory before you report done, commit, or open a pull request. `test-design` owns the cases, `manual-test` the run.
- **Never take the user's screen.** Any check that needs a real browser goes through the `manual-test` skill (`references/browser.md`): headless, and headed only once the user hands the machine over.
