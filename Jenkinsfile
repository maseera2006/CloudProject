
pipeline {
    agent any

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
                        echo "Pytest not found. Skipping framework-specific tests."
                        echo "Application runtime verification will be performed after deployment."
                    fi
                '''
            }
        }

        stage('Deploy') {
            steps {
                sh '''#!/bin/bash
                    set -o pipefail

                    docker save cloud-project-app | ssh cloudadmin@192.168.0.117 'docker load'

                    ssh cloudadmin@192.168.0.117 '
                        docker rm -f cloud-project-deployed || true
                        docker run -d --restart unless-stopped --name cloud-project-deployed -p 5001:5000 cloud-project-app
                    '
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    ssh cloudadmin@192.168.0.117 'docker ps'
                    ssh cloudadmin@192.168.0.117 'curl -f http://localhost:5001'
                '''
                echo 'Application deployed successfully on Ubuntu private server!'
            }
        }
    }
}
