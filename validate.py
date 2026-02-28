#!/usr/bin/env python3
"""
Validate all 4 quantum gravity models.

Runs exact diagonalization + VQE on Aer simulator for each target,
prints comparison table, and saves results to results/ directory.

Usage:
    python validate.py                    # All 4 models
    python validate.py wheeler_dewitt     # Single model
    python validate.py --verify-only      # Check Hamiltonians without VQE
"""

import sys
import os
import json
import time
import numpy as np

# Add parent dir to path if needed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from quantum_gravity_sim import (
    build_gravity_hamiltonian,
    exact_ground_state,
    exact_spectrum,
    run_gravity_simulation,
    GRAVITY_TARGETS,
)


def verify_hamiltonians():
    """Verify all 4 Hamiltonians are physically correct."""
    print("=" * 70)
    print("HAMILTONIAN VERIFICATION")
    print("=" * 70)
    
    all_ok = True
    for target_key in GRAVITY_TARGETS:
        info = GRAVITY_TARGETS[target_key]
        nq = info["num_qubits"]
        
        try:
            H_matrix, hamiltonian, e0, spectrum = build_gravity_hamiltonian(target_key)
            
            # Check Hermiticity
            herm_err = np.linalg.norm(H_matrix - H_matrix.conj().T)
            
            # Check SparsePauliOp roundtrip
            H_rebuilt = hamiltonian.to_matrix()
            roundtrip_err = np.linalg.norm(H_matrix - H_rebuilt)
            
            # Check dimensions
            expected_dim = 2 ** nq
            dim_ok = H_matrix.shape == (expected_dim, expected_dim)
            
            ok = herm_err < 1e-12 and roundtrip_err < 1e-12 and dim_ok
            all_ok = all_ok and ok
            
            status = "OK" if ok else "FAIL"
            print(f"\n  [{status}] {info['label']} ({target_key})")
            print(f"       Qubits: {nq}, Dim: {H_matrix.shape[0]}x{H_matrix.shape[1]}")
            print(f"       Pauli terms: {len(hamiltonian)}")
            print(f"       Hermiticity error: {herm_err:.2e}")
            print(f"       Roundtrip error:   {roundtrip_err:.2e}")
            print(f"       Exact E₀: {e0:.6f}")
            print(f"       Spectrum: [{', '.join(f'{e:.4f}' for e in spectrum[:4])}]")
            print(f"       Spectral gap: {spectrum[1] - spectrum[0]:.6f}")
            
        except Exception as e:
            all_ok = False
            print(f"\n  [FAIL] {info['label']} ({target_key})")
            print(f"       Error: {e}")
    
    print(f"\n{'=' * 70}")
    print(f"Verification: {'ALL PASSED' if all_ok else 'SOME FAILED'}")
    print(f"{'=' * 70}\n")
    return all_ok


def run_all_vqe(targets=None, max_iterations=None):
    """Run VQE on all targets and print comparison table."""
    if targets is None:
        targets = list(GRAVITY_TARGETS.keys())
    
    # Default iterations per target
    default_iters = {
        "spin_network_area": 50,
        "lqc_bounce": 50,
        "regge_gravity": 50,
        "wheeler_dewitt": 200,
    }
    
    results = {}
    print("=" * 70)
    print("VQE SIMULATION ON AER SIMULATOR")
    print("=" * 70)
    
    for t in targets:
        iters = max_iterations or default_iters.get(t, 50)
        info = GRAVITY_TARGETS[t]
        print(f"\n  Running {info['label']} ({info['num_qubits']}q, {iters} iters)...")
        
        t0 = time.time()
        result = run_gravity_simulation(
            target_key=t,
            backend_name="aer_simulator",
            shots=4096,
            max_iterations=iters,
            depth=3,
        )
        elapsed = time.time() - t0
        
        results[t] = result
        
        vqe_e0 = result["ground_energy"]
        exact_e0 = result["exact_E0"]
        dev = result["deviation_from_exact"]
        
        print(f"  Done in {elapsed:.1f}s: VQE={vqe_e0:.6f}, Exact={exact_e0:.6f}, Dev={dev:.2f}%")
        
        # Save to results/
        os.makedirs("results", exist_ok=True)
        with open(f"results/grav_{t}.json", "w") as f:
            json.dump(result, f, indent=2, default=str)
    
    # Print summary table
    print(f"\n{'=' * 70}")
    print(f"{'Model':<35} {'Qubits':>6} {'VQE E₀':>12} {'Exact E₀':>12} {'Dev':>8}")
    print(f"{'-' * 70}")
    for t in targets:
        r = results[t]
        info = GRAVITY_TARGETS[t]
        print(f"{info['label']:<35} {info['num_qubits']:>6} {r['ground_energy']:>12.6f} {r['exact_E0']:>12.6f} {r['deviation_from_exact']:>7.2f}%")
    print(f"{'=' * 70}")
    
    avg_dev = np.mean([results[t]["deviation_from_exact"] for t in targets])
    print(f"Average deviation: {avg_dev:.2f}%")
    print(f"Results saved to results/\n")
    
    return results


if __name__ == "__main__":
    if "--verify-only" in sys.argv:
        verify_hamiltonians()
    elif len(sys.argv) > 1 and sys.argv[1] in GRAVITY_TARGETS:
        verify_hamiltonians()
        run_all_vqe(targets=[sys.argv[1]])
    else:
        verify_hamiltonians()
        run_all_vqe()
