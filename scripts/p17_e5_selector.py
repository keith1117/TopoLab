"""Select a cold worker from the current problem. Selection is part of the row."""
def choose_worker(method, problem, uses_y_midplane):
    if method in ("uniform", "uniform-y-midplane"):
        return "D"
    if method not in ("Y/17", "Y/29", "Y/43"):
        raise ValueError("invalid P family role")
    opt = problem.optimization
    if opt.volume_fraction - opt.minimum_density < 2 * opt.move_limit and uses_y_midplane(problem):
        return "I"
    return "D"
