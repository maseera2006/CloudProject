pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                echo 'Source code retrieved from GitHub.'
            }
        }

        stage('Build') {
            steps {
                sh 'docker build -t cloud-project-app .'
            }
        }

        stage('Test') {
            steps {
                sh 'docker run --rm cloud-project-app pytest -v'
            }
        }

        stage('Deploy') {
            steps {
                sh 'docker rm -f cloud-project-deployed || true'
                sh 'docker run -d --name cloud-project-deployed -p 5001:5000 cloud-project-app'
            }
        }

        stage('Verify Deployment') {
            steps {
                sh 'docker ps'
                echo 'Application deployed successfully!'
            }
        }
    }
}