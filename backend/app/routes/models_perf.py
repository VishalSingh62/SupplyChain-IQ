from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import ModelPerformance, User
from app.services.auth_service import get_current_user, require_admin
from app.services.seed_service import ensure_seeded_and_trained

router = APIRouter(prefix="/api/models", tags=["Model Performance & Evaluation"])


@router.get("/performance")
def get_model_performance(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    rows = db.query(ModelPerformance).order_by(ModelPerformance.task_type, ModelPerformance.is_best.desc()).all()
    regression_models = []
    classification_models = []
    for m in rows:
        item = {
            "id": m.id,
            "model_key": m.model_key,
            "model_name": m.model_name,
            "task_type": m.task_type,
            "algorithm": m.algorithm,
            "is_best": m.is_best,
            "training_status": m.training_status,
            "dataset_source": m.dataset_source,
            "sample_count": m.sample_count,
            "mae": m.mae,
            "rmse": m.rmse,
            "mape": m.mape,
            "r2_score": m.r2_score,
            "accuracy": m.accuracy,
            "precision_score": m.precision_score,
            "recall_score": m.recall_score,
            "f1_score": m.f1_score,
            "roc_auc": m.roc_auc,
            "feature_importance": m.feature_importance_json or [],
            "training_duration_sec": m.training_duration_sec,
            "last_trained_at": m.last_trained_at.isoformat(),
        }
        if m.task_type == "regression":
            regression_models.append(item)
        else:
            classification_models.append(item)

    return {
        "regression_models": regression_models,
        "classification_models": classification_models,
        "all_models": regression_models + classification_models,
    }


@router.post("/retrain-all")
def retrain_all_models(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    res = ensure_seeded_and_trained(db, force_retrain=True)
    return {"status": "retrained", **res}
