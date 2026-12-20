
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                echo 'Source code retrieved from GitHub.'
            }
        }

        stage('Docker Connection') {
            steps {
                sh 'docker ps'
            }
        }

        stage('Build') {
            steps {
                sh 'docker build -t cloud-project-app .'
            }
        }

        stage('Build Complete') {
            steps {
                echo 'Docker image built successfully!'
            }
        }
    }
}
