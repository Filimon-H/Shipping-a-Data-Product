import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def telegram_state_dir(base_path: str) -> str:
    return os.path.join(base_path, "raw", "telegram_messages", "_state")


def channel_checkpoint_path(base_path: str, channel_name: str) -> str:
    state_dir = telegram_state_dir(base_path)
    ensure_dir(state_dir)
    return os.path.join(state_dir, f"{channel_name}.json")


def read_channel_checkpoint(base_path: str, channel_name: str) -> int:
    path = channel_checkpoint_path(base_path, channel_name)
    if not os.path.exists(path):
        return 0
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        last_id = int(payload.get("last_message_id", 0) or 0)
        return max(last_id, 0)
    except Exception:
        return 0


def write_channel_checkpoint(base_path: str, channel_name: str, last_message_id: int) -> str:
    out_path = channel_checkpoint_path(base_path, channel_name)
    payload: Dict[str, Any] = {
        "channel_name": channel_name,
        "last_message_id": int(last_message_id or 0),
        "updated_utc": datetime.now(timezone.utc).isoformat(),
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return out_path


def telegram_messages_partition_dir(base_path: str, date_str: str) -> str:
    return os.path.join(base_path, "raw", "telegram_messages", date_str)


def telegram_images_dir(base_path: str) -> str:
    return os.path.join(base_path, "raw", "images")


def channel_messages_json_path(base_path: str, date_str: str, channel_name: str) -> str:
    partition_dir = telegram_messages_partition_dir(base_path, date_str)
    ensure_dir(partition_dir)
    return os.path.join(partition_dir, f"{channel_name}.json")


def read_channel_messages_json(base_path: str, date_str: str, channel_name: str) -> List[Dict[str, Any]]:
    path = channel_messages_json_path(base_path, date_str, channel_name)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        return payload if isinstance(payload, list) else []
    except Exception:
        return []


def write_channel_messages_json(
    *,
    base_path: str,
    date_str: str,
    channel_name: str,
    messages: List[Dict[str, Any]],
) -> str:
    """Write messages for a (date, channel) partition to the raw data lake."""

    out_path = channel_messages_json_path(base_path, date_str, channel_name)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)
    return out_path


def upsert_channel_messages_json(
    *,
    base_path: str,
    date_str: str,
    channel_name: str,
    new_messages: List[Dict[str, Any]],
) -> str:
    existing = read_channel_messages_json(base_path, date_str, channel_name)

    merged_by_id: Dict[int, Dict[str, Any]] = {}
    for msg in existing:
        try:
            merged_by_id[int(msg.get("message_id"))] = msg
        except Exception:
            continue

    for msg in new_messages:
        try:
            merged_by_id[int(msg.get("message_id"))] = msg
        except Exception:
            continue

    merged = sorted(merged_by_id.values(), key=lambda m: int(m.get("message_id", 0)), reverse=True)
    return write_channel_messages_json(
        base_path=base_path,
        date_str=date_str,
        channel_name=channel_name,
        messages=merged,
    )


def manifest_path(base_path: str, date_str: str) -> str:
    partition_dir = telegram_messages_partition_dir(base_path, date_str)
    ensure_dir(partition_dir)
    return os.path.join(partition_dir, "_manifest.json")


def write_manifest(
    *,
    base_path: str,
    date_str: str,
    channel_message_counts: Dict[str, int],
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """Write a simple audit/metadata file for the day's scrape."""

    payload: Dict[str, Any] = {
        "date": date_str,
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "channels": channel_message_counts,
        "total_messages": sum(channel_message_counts.values()),
    }
    if extra:
        payload.update(extra)

    out_path = manifest_path(base_path, date_str)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return out_path
