"""Observe time by default. Desktop collection, storage and display are opt-in."""

from __future__ import annotations

import argparse
from pprint import pprint

from cassandra.about import APP_NAME, DESCRIPTION, VERSION
from cassandra.evaluation import (
    EvaluationEngine,
    EvaluationResult,
    RuleRegistry,
)
from cassandra.evaluation.rules import (
    ActiveDocumentRule,
    DocumentDirtyStateRule,
    ForegroundWindowRule,
)
from cassandra.memory.behavior import (
    EpisodeBuilder,
    EpisodeStore,
    TimelineBuilder,
    TimelineStore,
)
from cassandra.observation import (
    EnvironmentInfo,
    ObservationEngine,
    ObservationStore,
)
from cassandra.observation.comparer import ObservationComparer
from cassandra.observation.sensors import (
    ClipboardSensor,
    ScreenshotSensor,
    SensorRegistry,
    TimeSensor,
    WindowSensor,
)


def build_sensor_registry(
    *, window_title: bool = False, screenshot: bool = False, clipboard: bool = False
) -> SensorRegistry:
    """Instantiate only the requested sensors."""

    registry = SensorRegistry()

    registry.register(TimeSensor())
    if window_title:
        registry.register(WindowSensor())
    if screenshot:
        registry.register(ScreenshotSensor())
    if clipboard:
        registry.register(ClipboardSensor())

    return registry


def build_rule_registry() -> RuleRegistry:
    """Build the default evaluation rule profile."""

    registry = RuleRegistry()

    registry.register(ForegroundWindowRule())
    registry.register(ActiveDocumentRule())
    registry.register(DocumentDirtyStateRule())

    return registry


def print_evaluation_result(
    result: EvaluationResult,
) -> None:
    """Print findings produced by the evaluation engine."""

    print()
    print("Evaluation Findings")
    print("===================")
    print()

    if not result.has_findings:
        print("No meaningful findings detected.")
        return

    for index, finding in enumerate(
        result.findings,
        start=1,
    ):
        print(f"{index}. {finding.title}")
        print(f"   {finding.summary}")
        print(f"   Before     : {finding.before}")
        print(f"   After      : {finding.after}")
        print(f"   Confidence : {finding.confidence.value}")
        print(f"   Rule       : {finding.rule_name}")
        print()


def update_behavior_timeline(
    evaluation_result: EvaluationResult,
    *, show_details: bool = False,
) -> None:
    """Add evaluation findings to persistent behavioral memory."""

    timeline_store = TimelineStore()
    timeline = timeline_store.load_or_create()

    timeline_builder = TimelineBuilder()

    added_events = timeline_builder.add_to_timeline(
        result=evaluation_result,
        timeline=timeline,
    )

    timeline_path = timeline_store.save(timeline)
    if not show_details:
        return

    print()
    print(f"Behavior timeline saved: {timeline_path}")
    print(f"Behavior events added   : {len(added_events)}")
    print(
        f"Behavior events remembered: "
        f"{len(timeline)}"
    )


def print_behavior_episodes(*, show_details: bool = False) -> None:
    """Build, persist, and print classified behavioral episodes."""

    timeline_store = TimelineStore()
    timeline = timeline_store.load_or_create()

    episode_builder = EpisodeBuilder()
    episodes = episode_builder.build(timeline)

    episode_store = EpisodeStore()
    episode_path = episode_store.save(episodes)
    if not show_details:
        return

    print()
    print("Behavior Episodes")
    print("=================")
    print()

    if not episodes:
        print("No behavioral episodes detected.")
        print()
        print(
            f"Behavior episodes saved: "
            f"{episode_path}"
        )
        return

    for index, episode in enumerate(
        episodes,
        start=1,
    ):
        classification = episode.metadata.get(
            "classification",
            {},
        )

        confidence = classification.get(
            "confidence",
            "unknown",
        )

        print(f"{index}. {episode.title}")
        print(
            f"   Type       : "
            f"{episode.episode_type}"
        )
        print(
            f"   Events     : "
            f"{episode.event_count}"
        )
        print(
            f"   Started    : "
            f"{episode.started_at.isoformat()}"
        )

        if episode.ended_at is None:
            print("   Ended      : active")
        else:
            print(
                f"   Ended      : "
                f"{episode.ended_at.isoformat()}"
            )

        if episode.duration_seconds is None:
            print("   Duration   : active")
        else:
            print(
                f"   Duration   : "
                f"{episode.duration_seconds} seconds"
            )

        print(
            f"   Confidence : "
            f"{confidence}"
        )
        print()

    print(
        f"Behavior episodes saved: "
        f"{episode_path}"
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--clipboard", action="store_true", help="Read clipboard text")
    parser.add_argument("--window-title", action="store_true", help="Read active window title and bounds")
    parser.add_argument("--screenshot", action="store_true", help="Save all displays as PNG (requires --persist)")
    parser.add_argument("--persist", action="store_true", help="Store observations and update local behavior history")
    parser.add_argument("--show-details", action="store_true", help="Print raw observation and history details")
    args = parser.parse_args(argv)
    if args.screenshot and not args.persist:
        parser.error("--screenshot requires --persist because screenshots are saved to disk")

    print(f"{APP_NAME} v{VERSION}")
    print(DESCRIPTION)
    print()

    environment = EnvironmentInfo(
        name="Development Sandbox",
        type="simulated",
    )

    sensor_registry = build_sensor_registry(
        window_title=args.window_title, screenshot=args.screenshot, clipboard=args.clipboard
    )

    print(f"Environment : {environment.name}")
    print(f"Sensors     : {len(sensor_registry)}")
    print()

    for sensor in sensor_registry:
        print(f"- {sensor.name}")

    print()
    print("Collecting observation...\n")

    observation_engine = ObservationEngine(
        environment=environment,
        sensors=sensor_registry,
    )

    observation = observation_engine.observe()
    print(f"Successful sensors: {len(observation.sensors)} of {len(sensor_registry)}")
    if args.show_details:
        pprint(observation.to_dict(), sort_dicts=False)
    if not args.persist:
        return

    observation_store = ObservationStore()
    observation_path = observation_store.save(
        observation
    )

    print(f"Observation saved: {observation_path}" if args.show_details else "Observation saved.")

    try:
        previous, current = observation_store.latest_two()
    except FileNotFoundError:
        print()
        print(
            "Evaluation skipped: at least two saved "
            "observations are required."
        )
        return

    difference = ObservationComparer().compare(
        previous=previous,
        current=current,
    )

    rule_registry = build_rule_registry()

    evaluation_engine = EvaluationEngine(
        rules=rule_registry,
    )

    evaluation_result = evaluation_engine.evaluate(
        difference,
    )

    if args.show_details:
        print_evaluation_result(evaluation_result)
    update_behavior_timeline(evaluation_result, show_details=args.show_details)
    print_behavior_episodes(show_details=args.show_details)


if __name__ == "__main__":
    main()
