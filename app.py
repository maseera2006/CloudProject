
from flask import Flask, render_template, request, jsonify
import requests
import os
import re
import tempfile
import zipfile
from pathlib import Path
from io import BytesIO
from urllib.parse import quote

from analyzer import analyze_repository

from dockerfile_generator import generate_dockerfile

app = Flask(__name__)

JENKINS_URL = "http://host.docker.internal:8080"
JENKINS_USER = os.getenv("JENKINS_USER")
JENKINS_TOKEN = os.getenv("JENKINS_TOKEN")


def validate_github_url(repo_url):
    pattern = (
        r"^https://github\.com/"
        r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/?$"
    )

    match = re.fullmatch(pattern, repo_url)

    if not match:
        return None

    return match.group(1), match.group(2)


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

    if not validate_github_url(repo_url):
        return jsonify({
            "message": "Invalid GitHub repository URL."
        }), 400

    if not JENKINS_USER or not JENKINS_TOKEN:
        return jsonify({
            "message": "Jenkins credentials are not configured."
        }), 500

    try:
        response = requests.post(
            f"{JENKINS_URL}/job/Cloud-Deployment-Pipeline/buildWithParameters",
            data={"REPO_URL": repo_url},
            auth=(JENKINS_USER, JENKINS_TOKEN),
            timeout=15
        )

        if response.status_code != 201:
            return jsonify({
                "message": "Could not trigger Jenkins build.",
                "details": response.text[:300]
            }), 500

        return jsonify({
            "message": "Deployment pipeline started successfully!"
        })

    except requests.RequestException:
        return jsonify({
            "message": "Could not connect to Jenkins."
        }), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
