pipeline {
    agent any

    parameters {
        string(name: 'REPO_URL', defaultValue: '', description: 'Public GitHub repository URL')
        choice(name: 'DEPLOY_TARGET', choices: ['private', 'public', 'hybrid'], description: 'Deployment destination')
    }

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        IMAGE_NAME = 'cloud-project-app'
        CONTAINER_NAME = 'cloud-project-deployed'
        HOST_PORT = '5001'
    }

    stages {
        stage('Validate and Checkout') {
            steps {
                sh '''
                    set -eu
                    if ! echo "$REPO_URL" | grep -Eq '^https://github[.]com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$'; then
                        echo "Invalid public GitHub repository URL"
                        exit 1
                    fi
                    rm -rf app-source
                    git clone --depth 1 "$REPO_URL" app-source
                    test -d app-source
                    echo "Repository checked out."
                '''
            }
        }

        stage('Analyze and Prepare') {
            steps {
                sh '''
                    set -eu
                    python3 prepare_repository.py app-source deployment-metadata.json
                    echo "Generated/selected Dockerfile:"
                    sed -n '1,220p' app-source/Dockerfile
                    cat deployment-metadata.json
                '''
            }
        }

        stage('Build Image') {
            steps {
                sh '''
                    set -eu
                    docker build --pull -t "$IMAGE_NAME:$BUILD_NUMBER" -t "$IMAGE_NAME:latest" ./app-source
                '''
            }
        }

        
        stage('Container Smoke Test') {
            steps {
                sh '''
                    set -eu
                    APP_PORT=$(python3 -c 'import json; print(json.load(open("deployment-metadata.json"))["application_port"])')

                    docker rm -f cloud-project-smoke-test >/dev/null 2>&1 || true

                    cleanup() {
                        docker rm -f cloud-project-smoke-test >/dev/null 2>&1 || true
                    }
                    trap cleanup EXIT

                    docker run -d --name cloud-project-smoke-test "$IMAGE_NAME:$BUILD_NUMBER"

                    READY=0
                    for attempt in $(seq 1 20); do
                        if docker exec cloud-project-smoke-test wget -q -O /dev/null "http://127.0.0.1:${APP_PORT}/"; then
                            READY=1
                            break
                        fi
                        sleep 2
                    done

                    if [ "$READY" -ne 1 ]; then
                        echo "Container HTTP smoke test failed. Recent logs:"
                        docker logs cloud-project-smoke-test || true
                        exit 1
                    fi

                    echo "Container HTTP smoke test passed."
                '''
            }
        }


        stage('Transfer Image') {
            steps {
                sh '''
                    set -eu
                    if [ "$DEPLOY_TARGET" = "private" ] || [ "$DEPLOY_TARGET" = "hybrid" ]; then
                        : "${PRIVATE_UBUNTU_HOST:?Configure PRIVATE_UBUNTU_HOST in Jenkins global environment, e.g. cloudadmin@VM_IP}"
                        docker save "$IMAGE_NAME:$BUILD_NUMBER" | ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$PRIVATE_UBUNTU_HOST" 'docker load'
                    fi
                    if [ "$DEPLOY_TARGET" = "public" ] || [ "$DEPLOY_TARGET" = "hybrid" ]; then
                        : "${PUBLIC_UBUNTU_HOST:?Configure PUBLIC_UBUNTU_HOST in Jenkins global environment}"
                        docker save "$IMAGE_NAME:$BUILD_NUMBER" | ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$PUBLIC_UBUNTU_HOST" 'docker load'
                    fi
                '''
            }
        }

        stage('Deploy to Private Cloud') {
            when { expression { params.DEPLOY_TARGET == 'private' || params.DEPLOY_TARGET == 'hybrid' } }
            steps {
                sh '''
                    set -eu
                    APP_PORT=$(python3 -c 'import json; print(json.load(open("deployment-metadata.json"))["application_port"])')
                    case "$APP_PORT" in ''|*[!0-9]*) echo "Invalid application port"; exit 1 ;; esac
                    [ "$APP_PORT" -ge 1 ] && [ "$APP_PORT" -le 65535 ] || { echo "Invalid application port"; exit 1; }
                    ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$PRIVATE_UBUNTU_HOST" \\
                      "docker rm -f '$CONTAINER_NAME' >/dev/null 2>&1 || true; docker run -d --restart unless-stopped --name '$CONTAINER_NAME' -p '$HOST_PORT:$APP_PORT' '$IMAGE_NAME:$BUILD_NUMBER'"
                    echo "Deployed at host port $HOST_PORT on private server."
                '''
            }
        }

        stage('Deploy to Public Cloud') {
            when { expression { params.DEPLOY_TARGET == 'public' || params.DEPLOY_TARGET == 'hybrid' } }
            steps {
                sh '''
                    set -eu
                    : "${PUBLIC_UBUNTU_HOST:?Configure PUBLIC_UBUNTU_HOST in Jenkins global environment}"
                    APP_PORT=$(python3 -c 'import json; print(json.load(open("deployment-metadata.json"))["application_port"])')
                    case "$APP_PORT" in ''|*[!0-9]*) echo "Invalid application port"; exit 1 ;; esac
                    [ "$APP_PORT" -ge 1 ] && [ "$APP_PORT" -le 65535 ] || { echo "Invalid application port"; exit 1; }
                    ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$PUBLIC_UBUNTU_HOST" \
                      "docker rm -f '$CONTAINER_NAME' >/dev/null 2>&1 || true; docker run -d --restart unless-stopped --name '$CONTAINER_NAME' -p '$HOST_PORT:$APP_PORT' '$IMAGE_NAME:$BUILD_NUMBER'"
                    echo "Deployed at host port $HOST_PORT on public server."
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    set -eu
                    verify_server() {
                        SERVER="$1"
                        ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$SERVER" 'docker inspect -f "{{.State.Running}}" cloud-project-deployed' | grep -qx true
                        READY=0
                        for attempt in $(seq 1 15); do
                            CODE=$(ssh -o BatchMode=yes "$SERVER" "curl -sS --max-time 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:$HOST_PORT/ || true")
                            if [ -n "$CODE" ] && [ "$CODE" != '000' ]; then READY=1; echo "HTTP response from $SERVER: $CODE"; break; fi
                            sleep 2
                        done
                        if [ "$READY" -ne 1 ]; then
                            echo "No HTTP response from $SERVER on host port $HOST_PORT."
                            ssh "$SERVER" 'docker logs --tail 80 cloud-project-deployed' || true
                            return 1
                        fi
                        echo "Deployment verified on $SERVER at host port $HOST_PORT."
                    }
                    if [ "$DEPLOY_TARGET" = "private" ] || [ "$DEPLOY_TARGET" = "hybrid" ]; then
                        : "${PRIVATE_UBUNTU_HOST:?Configure PRIVATE_UBUNTU_HOST in Jenkins global environment}"
                        verify_server "$PRIVATE_UBUNTU_HOST"
                    fi
                    if [ "$DEPLOY_TARGET" = "public" ] || [ "$DEPLOY_TARGET" = "hybrid" ]; then
                        : "${PUBLIC_UBUNTU_HOST:?Configure PUBLIC_UBUNTU_HOST in Jenkins global environment}"
                        verify_server "$PUBLIC_UBUNTU_HOST"
                    fi
                '''
            }
        }
    }

    post {
        always {
            sh 'docker rm -f cloud-project-smoke-test >/dev/null 2>&1 || true'
        }
    }
}
