
from flask import Flask, render_template, request, jsonify
import requests
import os
import re

app = Flask(__name__)

JENKINS_URL = "http://host.docker.internal:8080"
JENKINS_USER = os.getenv("JENKINS_USER")
JENKINS_TOKEN = os.getenv("JENKINS_TOKEN")

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/deploy", methods=["POST"])
def deploy():
    data = request.get_json() or {}
    repo_url = data.get("repo_url", "").strip()

    pattern = r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$"

    if not re.fullmatch(pattern, repo_url):
        return jsonify({"message": "Invalid GitHub repository URL."}), 400

    if not JENKINS_USER or not JENKINS_TOKEN:
        return jsonify({"message": "Jenkins credentials are not configured."}), 500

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
