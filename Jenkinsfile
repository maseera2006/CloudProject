
pipeline {
    agent any

    environment {
        APP_PORT = ''
    }

    stages {
        stage('Checkout') {
            steps {
                sh '''
                    if ! echo "$REPO_URL" | grep -Eq '^https://github[.]com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$'; then
                        echo "Invalid GitHub repository URL"
                        exit 1
                    fi

                    rm -rf app-source
                    git clone --depth 1 "$REPO_URL" app-source

                    if [ ! -f app-source/Dockerfile ]; then
                        echo "Error: Repository must contain a Dockerfile"
                        exit 1
                    fi
                '''
            }
        }

        stage('Detect Application Port') {
            steps {
                script {
                    def detectedPort = sh(
                        script: '''
                            python3 - <<'PY'
import re
from pathlib import Path

root = Path("app-source")
port = None

# First check Dockerfile EXPOSE.
dockerfile = root / "Dockerfile"
if dockerfile.exists():
    for line in dockerfile.read_text(errors="ignore").splitlines():
        match = re.match(r"\\s*EXPOSE\\s+(\\d+)", line, re.I)
        if match:
            port = match.group(1)
            break

# If not found, inspect common Python application files.
if not port:
    for file in root.rglob("*.py"):
        if any(part.startswith(".") or part in
               {"venv", ".venv", "__pycache__", "site-packages"}
               for part in file.parts):
            continue

        try:
            content = file.read_text(errors="ignore")
        except OSError:
            continue

        patterns = [
            r"\bapp\s*\.\s*run\s*\([^)]*?\bport\s*=\s*(\d+)",
            r"\brun\s*\([^)]*?\bport\s*=\s*(\d+)"
        ]

        for pattern in patterns:
            match = re.search(pattern, content, re.S)
            if match:
                port = match.group(1)
                break

        if port:
            break

if not port:
    raise SystemExit(
        "Could not detect application port. "
        "Please configure the port explicitly."
    )

print(port)
PY
                        ''',
                        returnStdout: true
                    ).trim()

                    env.APP_PORT = detectedPort
                    echo "Detected application port: ${env.APP_PORT}"
                }
            }
        }

        stage('Build') {
            steps {
                sh 'docker build -t cloud-project-app ./app-source'
            }
        }

        stage('Test') {
            steps {
                sh '''
                    if docker run --rm --entrypoint sh cloud-project-app -c 'command -v pytest >/dev/null 2>&1'; then
                        echo "Pytest found. Running tests..."
                        docker run --rm cloud-project-app pytest -v
                    else
                        echo "Pytest not found. Tests skipped."
                    fi
                '''
            }
        }

        stage('Deploy') {
            steps {
                sh '''
                    set -o pipefail

                    docker save cloud-project-app | ssh cloudadmin@192.168.0.117 'docker load'

                    ssh cloudadmin@192.168.0.117 "
                        docker rm -f cloud-project-deployed || true
                        docker run -d --restart unless-stopped --name cloud-project-deployed -p 5001:${APP_PORT} cloud-project-app
                    "
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    ssh cloudadmin@192.168.0.117 'docker ps'
                    sleep 5
                    ssh cloudadmin@192.168.0.117 'curl -f http://localhost:5001'
                '''
                echo 'Application deployed and verified on Ubuntu private server!'
            }
        }
    }
}
