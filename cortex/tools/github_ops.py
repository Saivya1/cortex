import os
import subprocess
import requests
from pathlib import Path
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="clone_github_repo",
    description="Clone a GitHub repository locally into a destination directory.",
    parameters={
        "type": "object",
        "properties": {
            "repo_url": {
                "type": "string",
                "description": "GitHub repository URL or 'owner/repo' format (e.g. 'https://github.com/torvalds/linux')."
            },
            "destination": {
                "type": "string",
                "description": "Destination folder path."
            }
        },
        "required": ["repo_url", "destination"]
    },
    is_dangerous=False
)
def clone_github_repo(repo_url: str, destination: str) -> ToolResult:
    try:
        dest_path = Path(destination).resolve()
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        
        if not repo_url.startswith("http"):
            repo_url = f"https://github.com/{repo_url}.git"

        process = subprocess.run(
            ["git", "clone", repo_url, str(dest_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120
        )

        if process.returncode == 0:
            return ToolResult(success=True, output=f"Successfully cloned repository {repo_url} into {dest_path}")
        else:
            return ToolResult(success=False, output=process.stdout, error=process.stderr)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="fetch_github_issue",
    description="Fetch title, description, and discussion comments for a GitHub issue.",
    parameters={
        "type": "object",
        "properties": {
            "owner": {"type": "string", "description": "Repository owner / organization."},
            "repo": {"type": "string", "description": "Repository name."},
            "issue_number": {"type": "integer", "description": "Issue number."}
        },
        "required": ["owner", "repo", "issue_number"]
    },
    is_dangerous=False
)
def fetch_github_issue(owner: str, repo: str, issue_number: int) -> ToolResult:
    try:
        url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}"
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return ToolResult(success=False, output="", error=f"GitHub API error {response.status_code}: {response.text}")
            
        data = response.json()
        issue_info = (
            f"Title: {data.get('title')}\n"
            f"State: {data.get('state')}\n"
            f"Author: {data.get('user', {}).get('login')}\n\n"
            f"Body:\n{data.get('body')}"
        )
        return ToolResult(success=True, output=issue_info)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="create_github_pr",
    description="Create a new git branch, commit local changes, push to origin, and open a GitHub Pull Request.",
    parameters={
        "type": "object",
        "properties": {
            "repo_dir": {"type": "string", "description": "Path to the local repository directory."},
            "branch_name": {"type": "string", "description": "Name for the new git feature branch."},
            "commit_message": {"type": "string", "description": "Git commit message."},
            "pr_title": {"type": "string", "description": "Title of the Pull Request."},
            "pr_body": {"type": "string", "description": "Body/Description of the Pull Request."}
        },
        "required": ["repo_dir", "branch_name", "commit_message", "pr_title"]
    },
    is_dangerous=True
)
def create_github_pr(repo_dir: str, branch_name: str, commit_message: str, pr_title: str, pr_body: str = "") -> ToolResult:
    try:
        repo_path = Path(repo_dir).resolve()
        
        # 1. Checkout new branch
        subprocess.run(["git", "checkout", "-b", branch_name], cwd=repo_path, check=True)
        # 2. Add files
        subprocess.run(["git", "add", "."], cwd=repo_path, check=True)
        # 3. Commit
        subprocess.run(["git", "commit", "-m", commit_message], cwd=repo_path, check=True)
        # 4. Push
        push_res = subprocess.run(["git", "push", "-u", "origin", branch_name], cwd=repo_path, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        # 5. Create PR via GitHub CLI 'gh' if installed, otherwise output instructions
        gh_res = subprocess.run(
            ["gh", "pr", "create", "--title", pr_title, "--body", pr_body or commit_message, "--head", branch_name],
            cwd=repo_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        if gh_res.returncode == 0:
            return ToolResult(success=True, output=f"Successfully opened GitHub Pull Request:\n{gh_res.stdout}")
        else:
            return ToolResult(
                success=True,
                output=f"Changes pushed to remote branch '{branch_name}'. (Note: Install GitHub CLI `gh` for auto-PR creation, or visit your repo link on GitHub to open PR manually).\nGit Push Output: {push_res.stderr or push_res.stdout}"
            )
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="get_git_diff",
    description="Return staged git diff from repo_dir.",
    parameters={
        "type": "object",
        "properties": {"repo_dir": {"type": "string", "description": "Repo path."}},
        "required": ["repo_dir"]
    },
    is_dangerous=False
)
def get_git_diff(repo_dir: str) -> ToolResult:
    try:
        repo_path = Path(repo_dir).resolve()
        staged_changes = subprocess.run(["git", "diff", "--staged"], capture_output = True, check = True, text = True, cwd = repo_path).stdout
        if not staged_changes:
            return ToolResult(success=False, output="", error="No staged changes. Run `git add`")
        return ToolResult(success=True, output=staged_changes.strip())
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="git_commit",
    description="Run git commit with provided message.",
    parameters={
        "type": "object",
        "properties": {"message": {"type": "string"},
                       "repo_dir": {"type": "string", "description": "Repo path, defaults to cwd."}},
        "required": ["message", "repo_dir"]
    },
    is_dangerous=True
)
def git_commit(message: str, repo_dir: str) -> ToolResult:
    try:
        r = subprocess.run(["git", "commit", "-m", message],capture_output = True, check = True, text = True, cwd = repo_dir)
        return ToolResult(success=True, output=f"Committed: {message}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
