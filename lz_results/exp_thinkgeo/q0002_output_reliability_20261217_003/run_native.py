"""Fresh normal upstream inference; no scripted actions or historical responses."""
from pathlib import Path
BASE=Path(__file__).resolve().parent
def main():
    from rs_agent.cli import load_config
    from rs_agent.upstream_cli import configure_environment,read_public_inputs,run_samples
    config=load_config(BASE/"config.yaml")
    configure_environment(config)
    return run_samples(config,read_public_inputs(BASE/"inputs/inputs.jsonl"),BASE/"run_001")
if __name__=="__main__":raise SystemExit(main())
