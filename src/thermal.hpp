#pragma once
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <vector>

namespace hs {
struct Grid {
    int nx, ny;
    double width = 12.0, height = 8.0;
    double alpha = 0.008;        // effective mixing diffusivity, m^2/s
    double capacity = 20000.0;   // effective heat capacity per floor area, J/(m^2 K)
    double conductance = 100.0;  // cooling conductance per floor area, W/(m^2 K)
    double supply = 22.0;
    std::vector<double> temperature, next, source, cooling;
    Grid(int x, int y) : nx(x), ny(y), temperature(x*y, 22.0), next(x*y),
                         source(x*y, 0.0), cooling(x*y, 1.0) {
        if (x < 2 || y < 2) throw std::invalid_argument("grid dimensions must be >= 2");
    }
    double dx() const { return width / nx; }
    double dy() const { return height / ny; }
    double area() const { return dx()*dy(); }
    // Sufficient positivity/stability bound for forward Euler and the 5-point stencil.
    double stable_dt() const {
        double max_c = *std::max_element(cooling.begin(), cooling.end());
        return 1.0 / (2*alpha*(1/(dx()*dx()) + 1/(dy()*dy()))
                      + conductance*max_c/capacity);
    }
    // Zero normal heat flux at all four walls, using mirrored cell-center values.
    // OpenMP parallelizes independent output cells. Every substep has a barrier
    // before a single thread swaps the two buffers; its implicit barrier follows.
    void advance(int steps, double dt, int threads) {
        if (steps < 1 || dt <= 0 || threads < 1 || dt > stable_dt()*(1+1e-12))
            throw std::invalid_argument("invalid steps, threads, or unstable thermal timestep");
        const double ax = alpha/(dx()*dx()), ay = alpha/(dy()*dy());
        #pragma omp parallel num_threads(threads) if(threads > 1)
        {
            for (int step = 0; step < steps; ++step) {
                #pragma omp for schedule(static)
                for (int y = 0; y < ny; ++y) {
                    for (int x = 0; x < nx; ++x) {
                        const int i = y*nx+x;
                        const double t = temperature[i];
                        const double l = temperature[y*nx+std::max(0,x-1)];
                        const double r = temperature[y*nx+std::min(nx-1,x+1)];
                        const double b = temperature[std::max(0,y-1)*nx+x];
                        const double u = temperature[std::min(ny-1,y+1)*nx+x];
                        next[i] = t + dt*(ax*(l+r-2*t) + ay*(b+u-2*t)
                            + source[i]/capacity
                            - conductance*cooling[i]*(t-supply)/capacity);
                    }
                }
                #pragma omp single
                temperature.swap(next);
            }
        }
    }
    double peak() const { return *std::max_element(temperature.begin(), temperature.end()); }
};
}
