# Contributing

Bug reports and suggestions are welcome as GitHub issues. Use made-up data in examples and attached files, never real results.

For a change to the code:

- Run `RunTests.bat` before you send it, and add tests for what you changed. `RunTests.bat windows` also runs the tests that open Counter's window.
- Tests never send operating-system keyboard or mouse input (`SendInput`, pyautogui and the like). They send events inside Counter's page.
- Every file format Counter writes has a format number. Older formats are still read; newer ones are refused and left untouched.

**Sign off your commits** (`git commit -s`). The `Signed-off-by` line says you agree to the [Developer Certificate of Origin](https://developercertificate.org/): that you have the right to contribute the change under this project's licence, the Apache License 2.0.
