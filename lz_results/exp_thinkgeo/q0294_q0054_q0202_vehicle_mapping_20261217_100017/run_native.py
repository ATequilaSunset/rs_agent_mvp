"""Three fresh original-question runs, upstream only."""
import sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
def main():
    from rs_agent.cli import load_config
    from rs_agent.upstream_cli import configure_environment,read_public_inputs,run_samples
    config=load_config(BASE/"config.yaml")
    configure_environment(config)
    samples=read_public_inputs(BASE/"inputs/inputs.jsonl")
    order={"thinkgeo_q0294":0,"thinkgeo_q0054":1,"thinkgeo_q0202":2}
    samples.sort(key=lambda s:order[s["sample_id"]])
    return run_samples(config,samples,BASE/"run_001")
if __name__=="__main__":raise SystemExit(main())
