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
                sh 'docker run --rm cloud-project-app pytest -v'
            }
        }

        stage('Deploy') {
            steps {
                sh '''#!/bin/bash
                    set -o pipefail

                    docker save cloud-project-app | ssh cloudadmin@10.89.36.58 'docker load'

                    ssh cloudadmin@10.89.36.58 '
                        docker rm -f cloud-project-deployed || true
                        docker run -d --name cloud-project-deployed -p 5001:5000 cloud-project-app
                    '
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    ssh cloudadmin@10.89.36.58 'docker ps'
                    ssh cloudadmin@10.89.36.58 'curl -f http://localhost:5001'
                '''
                echo 'Application deployed successfully on Ubuntu private server!'
            }
        }
    }
}