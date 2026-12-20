
from flask import Flask, render_template, request, jsonify
import subprocess
import os
import uuid

app = Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/deploy", methods=["POST"])
def deploy():
    data = request.get_json()
    repo_url = data.get("repo_url", "").strip()

    if not repo_url.startswith("https://github.com/"):
        return jsonify({"message": "Invalid GitHub URL."}), 400

    project_id = str(uuid.uuid4())[:8]
    project_folder = os.path.join("repositories", project_id)

    os.makedirs("repositories", exist_ok=True)

    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, project_folder],
            check=True,
            capture_output=True,
            text=True
        )

        return jsonify({
            "message": "Repository downloaded successfully!",
            "project_id": project_id
        })

    except subprocess.CalledProcessError as error:
        return jsonify({
            "message": "Could not download repository. Check the URL and repository access."
        }), 400

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
