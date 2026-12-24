
from flask import Flask, render_template, request, jsonify
import requests
import os
import re
import tempfile
import zipfile
from pathlib import Path
from io import BytesIO
from urllib.parse import quote
from urllib.parse import urlparse

from analyzer import analyze_repository

from dockerfile_generator import generate_dockerfile

app = Flask(__name__)

JENKINS_URL = os.getenv("JENKINS_URL", "http://host.docker.internal:8080").rstrip("/")
JENKINS_USER = os.getenv("JENKINS_USER")
JENKINS_TOKEN = os.getenv("JENKINS_TOKEN")
PRIVATE_SERVER_HOST = os.getenv("PRIVATE_SERVER_HOST", "").strip()
PUBLIC_SERVER_URL = os.getenv("PUBLIC_SERVER_URL", "").rstrip("/")
PUBLIC_SERVER_HOST = os.getenv("PUBLIC_UBUNTU_HOST", "")


def validate_github_url(repo_url):
    pattern = (
        r"^https://github\.com/"
        r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/?$"
    )

    match = re.fullmatch(pattern, repo_url)

    if not match:
        return None

    return match.group(1), match.group(2)


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():

    data = request.get_json() or {}
    repo_url = data.get("repo_url", "").strip()

    repo_details = validate_github_url(repo_url)

    if not repo_details:
        return jsonify({
            "message": "Invalid GitHub repository URL."
        }), 400

    owner, repository = repo_details

    try:
        # Get the repository's default branch
        api_url = (
            f"https://api.github.com/repos/{owner}/{repository}"
        )

        response = requests.get(
            api_url,
            headers={"User-Agent": "Cloud-Deployment-Platform"},
            timeout=20
        )

        if response.status_code != 200:
            return jsonify({
                "message": "Could not access the public GitHub repository."
            }), 400

        branch = response.json().get("default_branch")

        if not branch:
            return jsonify({
                "message": "Could not identify the repository's default branch."
            }), 400

        # Download the repository as a ZIP file
        archive_url = (
            f"https://codeload.github.com/"
            f"{owner}/{repository}/zip/refs/heads/{quote(branch, safe='')}"
        )

        response = requests.get(archive_url, timeout=60)

        if response.status_code != 200:
            return jsonify({
                "message": "Could not download the repository."
            }), 400

        if len(response.content) > 100 * 1024 * 1024:
            return jsonify({
                "message": "Repository ZIP exceeds the 100 MB limit."
            }), 400

        # Extract and analyze the repository
        with tempfile.TemporaryDirectory() as temp_dir:

            with zipfile.ZipFile(BytesIO(response.content)) as archive:

                # Prevent unsafe ZIP paths
                for member in archive.infolist():
                    destination = (
                        Path(temp_dir) / member.filename
                    ).resolve()

                    if os.path.commonpath(
                        [temp_dir, str(destination)]
                    ) != str(Path(temp_dir).resolve()):
                        return jsonify({
                            "message": "Unsafe repository archive."
                        }), 400

                archive.extractall(temp_dir)

            extracted_folders = list(Path(temp_dir).iterdir())

            if not extracted_folders:
                return jsonify({
                    "message": "The repository is empty."
                }), 400

            project_path = str(extracted_folders[0])

            analysis = analyze_repository(project_path)

            generated_dockerfile = None
            analysis["dockerfile_generated"] = False

            if not analysis["dockerfile_exists"]:
                generated_dockerfile = generate_dockerfile(analysis)
                analysis["dockerfile_generated"] = generated_dockerfile is not None

        return jsonify({
            "message": "Repository analyzed successfully!",
            "repository": repo_url,
            "analysis": analysis,
            "generated_dockerfile": generated_dockerfile
        })

    except requests.RequestException:
        return jsonify({
            "message": "Could not connect to GitHub."
        }), 500

    except zipfile.BadZipFile:
        return jsonify({
            "message": "The downloaded repository is not a valid ZIP file."
        }), 400

    except Exception as error:
        return jsonify({
            "message": "Repository analysis failed.",
            "details": str(error)
        }), 500


@app.route("/deploy", methods=["POST"])
def deploy():
    data = request.get_json() or {}
    repo_url = data.get("repo_url", "").strip()
    deploy_target = data.get("deploy_target", "private").strip().lower()

    if not validate_github_url(repo_url):
        return jsonify({"message": "Invalid GitHub repository URL."}), 400
    if deploy_target not in {"public", "private", "hybrid"}:
        return jsonify({"message": "Choose public, private or hybrid deployment."}), 400
    if deploy_target in {"private", "hybrid"} and not os.getenv("PRIVATE_SERVER_HOST"):
        return jsonify({"message": "Private server is not configured. Set PRIVATE_SERVER_HOST to the Ubuntu VM address reachable from your browser."}), 503
    if deploy_target in {"public", "hybrid"} and (not PUBLIC_SERVER_URL or not PUBLIC_SERVER_HOST):
        return jsonify({"message": "Public server is not configured yet. Complete AWS setup and configure PUBLIC_SERVER_URL and PUBLIC_UBUNTU_HOST in the dashboard environment."}), 503
    if not JENKINS_USER or not JENKINS_TOKEN:
        return jsonify({"message": "Jenkins credentials are not configured."}), 500

    try:
        response = requests.post(
            f"{JENKINS_URL}/job/Cloud-Deployment-Pipeline/buildWithParameters",
            data={"REPO_URL": repo_url, "DEPLOY_TARGET": deploy_target},
            auth=(JENKINS_USER, JENKINS_TOKEN),
            timeout=20
        )
        if response.status_code not in (200, 201, 202):
            return jsonify({"message": "Could not trigger Jenkins build.", "details": response.text[:300]}), 500

        queue_url = response.headers.get("Location")
        if not queue_url:
            return jsonify({"message": "Jenkins accepted the request but did not return a queue reference."}), 502
        return jsonify({
            "message": "Deployment pipeline queued successfully.",
            "queue_url": queue_url,
            "deploy_target": deploy_target
        }), 202
    except requests.RequestException as error:
        return jsonify({"message": "Could not connect to Jenkins.", "details": str(error)}), 500


@app.route("/deployment-status", methods=["GET"])
def deployment_status():
    queue_url = request.args.get("queue_url", "").strip()
    deploy_target = request.args.get("deploy_target", "private").strip().lower()
    if not queue_url or not JENKINS_USER or not JENKINS_TOKEN:
        return jsonify({"message": "Missing Jenkins queue reference or credentials."}), 400
    if deploy_target not in {"private", "public", "hybrid"}:
        return jsonify({"message": "Invalid deployment target."}), 400

    # Only allow queue URLs belonging to the configured Jenkins instance.
    parsed = urlparse(queue_url)
    base = urlparse(JENKINS_URL)
    if parsed.scheme != base.scheme or parsed.netloc != base.netloc or not parsed.path.startswith("/queue/item/"):
        return jsonify({"message": "Invalid Jenkins queue reference."}), 400

    try:
        queue_response = requests.get(queue_url.rstrip("/") + "/api/json", auth=(JENKINS_USER, JENKINS_TOKEN), timeout=10)
        queue_response.raise_for_status()
        queue = queue_response.json()
        executable = queue.get("executable")
        if not executable:
            return jsonify({"building": not queue.get("cancelled", False), "cancelled": queue.get("cancelled", False), "message": "Waiting for an available Jenkins executor."})

        build_url = executable.get("url")
        build_parsed = urlparse(build_url or "")
        if build_parsed.netloc != base.netloc or not build_parsed.path.startswith("/job/"):
            return jsonify({"message": "Jenkins returned an unexpected build URL."}), 502
        build_response = requests.get(build_url.rstrip("/") + "/api/json", auth=(JENKINS_USER, JENKINS_TOKEN), timeout=10)
        build_response.raise_for_status()
        build = build_response.json()
        log_response = requests.get(build_url.rstrip("/") + "/consoleText", auth=(JENKINS_USER, JENKINS_TOKEN), timeout=15)
        log_response.raise_for_status()
        log_text = log_response.text[-18000:]
        port_match = re.findall(r"(?:host port|deployed at|HOST_PORT)[^0-9]{0,30}(\d{2,5})", log_text, re.I)
        app_port = port_match[-1] if port_match else None
        application_url = None
        secondary_application_url = None
        if app_port and build.get("result") == "SUCCESS":
            # Jenkins logs report the externally published host port (not the
            # container's internal application port).
            if deploy_target == "private":
                application_url = f"http://{PRIVATE_SERVER_HOST}:{app_port}"
            elif deploy_target == "public":
                application_url = f"{PUBLIC_SERVER_URL}:{app_port}"
            elif deploy_target == "hybrid":
                application_url = f"http://{PRIVATE_SERVER_HOST}:{app_port}"
                # The dashboard renders both destinations when hybrid deployment succeeds.
                secondary_application_url = f"{PUBLIC_SERVER_URL}:{app_port}"
            else:
                secondary_application_url = None
        else:
            secondary_application_url = None
        return jsonify({
            "building": build.get("building", False),
            "result": build.get("result"),
            "build_number": build.get("number"),
            "stage_log": log_text,
            "application_port": app_port,
            "application_url": application_url,
            "secondary_application_url": secondary_application_url if deploy_target == "hybrid" else None,
            "message": "Pipeline is running." if build.get("building") else ("Deployment completed." if build.get("result") == "SUCCESS" else "Deployment finished with errors.")
        })
    except requests.RequestException as error:
        return jsonify({"message": "Could not retrieve Jenkins pipeline status.", "details": str(error)}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
