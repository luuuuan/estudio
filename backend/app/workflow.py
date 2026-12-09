STAGES = ["script", "images", "video_voice", "final_review"]
NEXT_STAGE = {
    "script": "images",
    "images": "video_voice",
    "video_voice": "final_review",
    "final_review": "completed",
}

def approved_list(raw: str) -> list[str]:
    return [item for item in raw.split(",") if item]

def approve_stage(project):
    current = project.current_stage
    approved = approved_list(project.approved_stages)
    if current not in STAGES:
        raise ValueError("Este projeto não possui etapa pendente.")
    if current not in approved:
        approved.append(current)
    project.approved_stages = ",".join(approved)
    project.current_stage = NEXT_STAGE[current]
    if project.current_stage == "completed":
        project.status = "ready_for_export"
    return project

def reject_stage(project):
    project.status = "needs_revision"
    return project
