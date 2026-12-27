# Contribute to Spring Coordinator

Start with [a beginner task](https://github.com/Cyberstorm007/spring-coordinator/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) or propose an integration. First-time contributions, documentation and accessibility fixes are welcome.

1. Fork the repository, clone your fork and create a topic branch from main.
2. With Python 3.11+ run `python -m unittest -v`, `python coordinator.py demo` and `python coordinator.py dashboard --sample`. No account or paid service is needed for these local tests.
3. Add a small failing test before changing behavior. For dashboard changes check keyboard navigation, narrow layouts and malicious-looking task names. Use synthetic inputs.
4. Update the README and open a pull request explaining the use case, changes and tests. Link the related issue. Preserve attribution and credit new contributors accurately.

## Design constraints

Keep default installs dependency-free. Preserve the CLI and queue schema or document migration. Never execute task prompts as code. Avoid logging tokens, credentials, real queue contents or database files. Discuss new network integrations before implementing them.

For worker changes, test simultaneous claims, lease expiry and cancellation. Dashboard data is an allowlist. New fields must be reviewed for disclosure.

## Packaging

Use `python -m build` and `python -m twine check dist/*` with those developer tools installed. Only maintainers publish from main with the manual publish.yml workflow and PyPI trusted publishing. Never put credentials in a pull request.
