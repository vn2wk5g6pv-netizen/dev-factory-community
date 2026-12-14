# Contributing

Start with a failing test for one specific behavior. Keep fixtures local and synthetic. The suite runs with Python 3.10+ and Git 2.28+ on Linux or macOS.

```sh
python3 -m unittest discover -v
python3 -m dfcommunity demo
```

For changes to the GitHub adapter, simulate both the first request and a retry after partial success. For changes to model prompts, include a malformed response test. Describe the user-visible change and list what you actually ran in your pull request. Never attach private issue text, production reports or credentials.

For the optional container test, pull a trusted Python image first, then run

```sh
docker pull python:3.12-slim
DF_TEST_IMAGE=python:3.12-slim python3 -m unittest -v tests.test_container
```

This exercises the demo candidates inside an actual container and checks that the first failure comes from the acceptance assertion.
