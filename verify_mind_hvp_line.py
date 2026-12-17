"""Run a compact HVP line through the actual MindHVP runtime."""
import os
import json
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
AI = os.path.join(HERE, 'hcl-ai')
ENGINE = os.path.join(AI, 'engine')
MIND = os.path.join(AI, 'mind')


def main():
    if len(sys.argv) > 1:
        supplied = open(sys.argv[1]).read().strip()
        if supplied.startswith('{'):
            line = json.loads(supplied)['line']
        else:
            line = supplied
    else:
        sys.path[:0] = [ENGINE, MIND]
        from weight_hvp import DerivedWeightFilter
        line = DerivedWeightFilter().derive(
            {'layer.weight': [[0.1, -0.2], [0.3, 0.4]]},
            {'hidden_size': 2},
        )['line']

    with tempfile.TemporaryDirectory() as tmp:
        state = os.path.join(tmp, 'mind-hvp.line')
        open(state, 'w').write(line + '\n')
        env = dict(os.environ)
        env['PYTHONPATH'] = os.pathsep.join([AI, ENGINE, MIND])
        proc = subprocess.run(
            [sys.executable, os.path.join(MIND, 'mind_hvp.py'), '--state', state],
            input='line runtime check\n\n', text=True, capture_output=True,
            env=env,
        )
        if proc.returncode:
            raise RuntimeError(proc.stderr or proc.stdout)
        output = proc.stdout
        assert 'mind-HVP ready' in output
        assert 'alpha=True' in output
        saved = open(state).read().strip()
        assert saved and saved != line, 'the runtime did not compose and save the query'
        print('ALL CHECKS PASSED — compact HVP line loaded and executed by MindHVP')
        print(output.strip())
        print('saved line after query:', saved)


if __name__ == '__main__':
    main()
