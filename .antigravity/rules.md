# TalentFlow OS — Multi-Developer Engineering Rules

To guarantee conflict-free parallel collaboration across GitHub feature branches, all contributors and AI coding agents must strictly adhere to the following rules:

1. **Strict Module Isolation:** Developers must only write module code inside their assigned `backend/app/modules/mX_*` and `frontend/src/modules/mX_*` directories to prevent Git merge conflicts. Do not edit another developer's module directory or shared layout/core files on feature branches without coordinating a shared PR.
2. **Unified Employee & Access Graph:** Never create isolated entity tables; always extend or query the shared `backend/app/core/models.py` schema (`User`, `Job`, `Candidate`, `InterviewScorecard`, `Employee`, `OnboardingTask`, `AssetAndAccess`, `PolicyDocumentChunk`).
3. **Explainable AI Outputs:** Every AI prediction (Resume Match, Day-1 Delay Risk, Offboarding Risk) must return structured human-readable reasons (SHAP attributions, consensus flags, or skill-gap JSON). Never return opaque scalar scores alone.
4. **Local-First Embeddings:** Use local `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions) for embeddings so all features run locally without requiring external API keys.
