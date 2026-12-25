# Module 9 support-ticket router

This project will route support tickets with FastAPI and a local mock classifier.
This setup commit contains only the project dependencies and configuration.

## Setup

From the repository root, activate your existing virtual environment.
Tested with Python 3.14.10. Confirm the printed interpreter belongs to that environment.

```sh
python -c "import sys; assert sys.prefix != sys.base_prefix; print(sys.executable)"
python -m pip check
python -m pip install --dry-run -r requirements.txt
```

Review the preview before installing. In a shared environment, stop if pip
would replace existing packages. Skip the install if everything is satisfied.

```sh
python -m pip install -r requirements.txt
python -m pip check
python -c "import fastapi, uvicorn, httpx, pytest, mlflow, sklearn"
```
