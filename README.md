# CloudDeploy — private-first hybrid deployment platform

## What it does
- Flask dashboard accepts a public GitHub repository URL.
- Jenkins performs checkout, repository detection/preparation, image build, smoke test, image transfer, deployment and verification.
- Dashboard polls the real Jenkins queue/build API and displays the console output and deployment URL.
- Private, Public and Hybrid targets are already present in the final UI. Public/Hybrid are rejected until their AWS host and URL are configured; the frontend does not need redesign later.

## Current scope
The current setup is intended to be completed against the existing private Ubuntu VM first. It is best-effort support for common application layouts, not a guarantee for every repository. Monorepos, multi-service systems, databases, private packages, custom build requirements, and non-web programs may need manual configuration. A detected port or conventional entry point can be wrong; review the analysis and logs.

## Dashboard environment
Set these variables where the Flask dashboard runs:
- `JENKINS_URL` (default `http://host.docker.internal:8080`)
- `JENKINS_USER`
- `JENKINS_TOKEN`
- `PRIVATE_SERVER_HOST` (private VM address reachable by the user's browser)
- `PUBLIC_SERVER_URL` and `PUBLIC_UBUNTU_HOST` only after AWS setup

Do not commit credentials or private SSH keys.

## Jenkins environment and SSH
Configure `PRIVATE_UBUNTU_HOST` in Jenkins as `username@private-vm-ip`. Jenkins' runtime must have Docker CLI access to its Docker daemon and SSH key-based access to the VM. The remote Ubuntu user must be allowed to run Docker. Keep SSH restricted to trusted source addresses.

The Jenkinsfile does not contain a VM IP or private key. It expects the SSH identity to be provisioned securely in the Jenkins runtime. Public deployment additionally expects `PUBLIC_UBUNTU_HOST`.

## Important security warning
Building a repository-provided Dockerfile executes its build instructions. Only deploy repositories you trust. This project is a learning/demo platform, not a hardened multi-tenant service. Do not expose the dashboard or Jenkins publicly without authentication, authorization, CSRF protection, rate limits, secret management and isolation.

## Dashboard container
Build from this folder with `docker build -t clouddeploy-dashboard .`. Run it with the environment variables above and publish container port 5000. The default Jenkins URL works when the dashboard container shares a Docker host with Jenkins and `host.docker.internal` resolves there.

## Validation status
Python syntax, Flask route tests, analyzer/preparation fixtures, and Dockerfile generation checks are included in the delivery notes. A real Jenkins-to-VM deployment still must be tested in your environment because this workspace cannot access your Jenkins instance, SSH identity or private VM.

## Tests
Install development dependencies with `pip install -r requirements-dev.txt`, then run `pytest -q`. The included repository tests exercise Python detection, Flask Dockerfile generation, static HTML generation and invalid manifest handling. The dashboard route tests exercise the Flask API and configuration gates. They require the dependencies in `requirements-dev.txt`.
