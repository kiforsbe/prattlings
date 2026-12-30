# Contributing to Spoken replies

Bug reports, focused improvements and documentation are welcome. Follow the
[code of conduct](CODE_OF_CONDUCT.md).

## Before starting

- Search existing issues and use the bug report or feature request form.
- Discuss new dependencies, and anything that sends or stores more data, in an issue first.
- Read [README.md](README.md), [DEVELOPERS.md](DEVELOPERS.md) and [ARCHITECTURE.md](ARCHITECTURE.md).
- Follow [SECURITY.md](SECURITY.md) for vulnerabilities and [SUPPORT.md](SUPPORT.md) for questions.

## Develop and verify

```powershell
./scripts/verify.ps1
```

Record the exact result, and what you listened to yourself: the tests use a stand-in for Haiku, the
app and the speech program, so they cannot tell whether something sounds right.

## Submit a pull request

Use the template to explain the problem, resulting behavior, verification and limitations. Keep
changes focused, update affected documentation, and add a short Unreleased changelog entry.

Contributions use the repository's [MIT license](LICENSE).
