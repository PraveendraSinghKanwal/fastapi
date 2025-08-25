# Copilot Instructions for AI Coding Agents

## Project Overview
This codebase is a minimal Python project for experimenting with Microsoft authentication flows using the `msal` library. It contains two main files:
- `test.py`: Contains a placeholder class with no implemented logic.
- `test1.py`: Demonstrates two approaches for acquiring an access token using Microsoft identity platform (ConfidentialClientApplication and PublicClientApplication).

## Key Components & Data Flow
- **Authentication Logic**: All authentication logic is in `test1.py`. The code shows how to:
  - Use `ConfidentialClientApplication` to generate an authorization URL and (intended) to exchange an authorization code for an access token.
  - Use `PublicClientApplication` to initiate a device code flow for user authentication.
- **No Modularization**: There are no packages, modules, or reusable components. All logic is in top-level scripts.
- **No Build/Test Workflow**: There are no build scripts, test files, or automation. All code is run directly as Python scripts.

## Developer Workflows
- **Run scripts directly**: Use `python test1.py` to execute authentication flows. There are no CLI arguments or configuration files.
- **Manual Steps**: For both authentication flows, manual browser interaction is required. The user must:
  - Log in via the browser and copy the authorization code (for confidential client flow).
  - Enter a device code and complete authentication in the browser (for device code flow).
- **No Automated Tests**: There are no tests. All verification is manual.

## Project-Specific Patterns
- **Credentials in Source**: Client secrets and IDs are hardcoded in `test1.py`. This is not recommended for production but is used here for experimentation.
- **Commented Code**: Both authentication flows are present but commented out depending on which is being tested.
- **No Error Handling**: There is no error handling or logging.

## External Dependencies
- `msal` (Microsoft Authentication Library for Python)
- `webbrowser` (standard library)

## Example Usage
```python
client = ConfidentialClientApplication(client_id=client_id, client_credential=client_secret)
authorization_url = client.get_authorization_request_url(scope)
webbrowser.open(authorization_url)
# User must manually copy the authorization code from the redirected URL
```

## Recommendations for AI Agents
- Focus on `test1.py` for all authentication logic and experimentation.
- If adding new authentication flows, follow the pattern of top-level script experimentation.
- If modularizing, create new files or folders as needed—no architectural constraints exist yet.
- If introducing tests, create a new file (e.g., `test_auth.py`).
- Do not assume any build, lint, or test automation is present.

---
_Last updated: August 19, 2025_
