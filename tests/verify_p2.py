"""P2 快速验证：跑一个 struggling 场景检查红指标"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agora.steward import Steward
from agora.testing.runner import ScenarioRunner, Scenario


def main():
    steward = Steward(blueprints_dir=Path(__file__).parent.parent / "blueprints")
    runner = ScenarioRunner(steward, verbose=False)

    scenario = Scenario("calculus-struggling-test", "微积分 × Struggling",
                        "calculus", "struggling", max_turns=10)
    metrics = runner.run_scenario(scenario)

    print(metrics.summary())
    print()

    # 打印每轮的红指标
    print("Turn | Stage           | Actual | Eval  | EvalOK | Leak | Fast | Rep")
    print("-" * 75)
    for t in metrics.turn_details:
        print(f"{t.turn_index:4d} | {t.stage:<15s} | "
              f"{'✅' if t.student_actual_correct else '❌':6s} | "
              f"{t.eval_correctness:5.2f} | "
              f"{'✅' if t.eval_accurate else '❌':6s} | "
              f"{'🔴' if t.coach_leaked_answer else '  ':4s} | "
              f"{'🔴' if t.advancement_too_fast else '  ':4s} | "
              f"{'🔴' if t.repeated_response else '  ':4s}")


if __name__ == "__main__":
    main()
