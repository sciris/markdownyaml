# Contributing

Welcome! Contributions and suggestions of all kinds are appreciated.

- By participating in this project, you agree to follow the [code of conduct](https://github.com/sciris/markdownyaml/blob/main/CODE_OF_CONDUCT.md).
- Feel free to [open an issue](https://github.com/sciris/markdownyaml/issues) on more or less anything. If a file isn't read the way you expect, please include the smallest example that shows it.
- Pull requests should be made against `main`. Please follow the [Sciris style guide](https://docs.sciris.org/style_guide.html), add a test for anything new, and add a line to `CHANGELOG.md`.
- The format is defined in `markdownyaml/spec.md`. If you're proposing a change to it, please open an issue first; the spec, the README, the docstring in `markdownyaml/__init__.py`, and the code should all agree.

To install for development and run the tests:

```bash
git clone https://github.com/sciris/markdownyaml.git
cd markdownyaml
pip install -e .[test]
pytest tests
```

If you have any other questions, please email <info@sciris.org>. Thank you!
