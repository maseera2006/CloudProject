
pipeline {
    agent any

    environment {
        IMAGE_NAME = 'cloud-project-app'
        CONTAINER_NAME = 'cloud-project-deployed'
        UBUNTU_HOST = 'cloudadmin@192.168.0.117'
        HOST_PORT = '5001'
    }

    stages {

        stage('Checkout Application') {
            steps {
                sh '''
                    if ! echo "$REPO_URL" | grep -Eq '^https://github[.]com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$'; then
                        echo "Invalid GitHub repository URL"
                        exit 1
                    fi

                    rm -rf app-source
                    git clone --depth 1 "$REPO_URL" app-source

                    echo "Application repository downloaded."
                '''
            }
        }

        stage('Prepare Repository') {
            steps {
                sh '''
                    python3 prepare_repository.py app-source deployment-metadata.json
                '''

                sh '''
                    echo "Generated or existing Dockerfile:"
                    cat app-source/Dockerfile

                    echo "Deployment metadata:"
                    cat deployment-metadata.json
                '''
            }
        }

        stage('Build') {
            steps {
                sh '''
                    docker build -t "$IMAGE_NAME" ./app-source
                '''
            }
        }

        stage('Test') {
            steps {
                sh '''
                    if docker run --rm --entrypoint sh "$IMAGE_NAME" -c 'command -v pytest >/dev/null 2>&1'; then
                        echo "Pytest found. Running tests..."

                        docker run --rm --entrypoint pytest "$IMAGE_NAME" -v
                    else
                        echo "Pytest unavailable. Automated tests skipped."
                    fi
                '''
            }
        }

        
        stage('Deploy to Private Cloud') {
            steps {
                sh '''
                    set -e
                    set -o pipefail

                    # Read the application port directly from metadata.
                    APP_PORT=$(python3 -c 'import json; print(json.load(open("deployment-metadata.json"))["application_port"])')

                    echo "Application container port: $APP_PORT"

                    if ! echo "$APP_PORT" | grep -Eq '^[0-9]+$'; then
                        echo "Invalid application port."
                        exit 1
                    fi

                    echo "Transferring Docker image to Ubuntu..."

                    docker save "$IMAGE_NAME" | ssh "$UBUNTU_HOST" 'docker load'

                    echo "Starting application on Ubuntu..."

                    ssh "$UBUNTU_HOST" "
                        docker rm -f $CONTAINER_NAME || true

                        docker run -d \
                            --restart unless-stopped \
                            --name $CONTAINER_NAME \
                            -p $HOST_PORT:$APP_PORT \
                            $IMAGE_NAME
                    "

                    echo "Deployment command completed."
                '''
            }
        }


        stage('Verify Deployment') {
            steps {
                sh '''
                    echo "Checking deployed container..."

                    ssh "$UBUNTU_HOST" 'docker ps'

                    sleep 5

                    echo "Testing application response..."

                    ssh "$UBUNTU_HOST" 'curl -f --max-time 15 http://localhost:5001/'
                '''

                echo 'Application deployed and verified on Ubuntu private server!'
            }
        }
    }
}
