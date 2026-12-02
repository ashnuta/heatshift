CXX = g++
MPICXX = mpicxx
CXXFLAGS = -O3 -std=c++17 -Wall -Wextra -Wpedantic
OMP = -fopenmp

.PHONY: all serial mpi test clean
all: build/heatshift build/heatshift_serial build/test_thermal

build:
	mkdir -p build

build/heatshift: src/main.cpp src/thermal.hpp src/simulation.hpp | build
	$(CXX) $(CXXFLAGS) $(OMP) src/main.cpp -o $@ $(LDLIBS)

build/heatshift_mpi: src/main.cpp src/thermal.hpp src/simulation.hpp | build
	$(MPICXX) $(CXXFLAGS) $(OMP) -DHEATSHIFT_MPI src/main.cpp -o $@ $(LDLIBS)

build/heatshift_serial: src/main.cpp src/thermal.hpp src/simulation.hpp | build
	$(CXX) $(CXXFLAGS) -Wno-unknown-pragmas src/main.cpp -o $@

serial: build/heatshift_serial

build/test_thermal: tests/test_thermal.cpp src/thermal.hpp | build
	$(CXX) $(CXXFLAGS) $(OMP) tests/test_thermal.cpp -o $@

mpi: build/heatshift_mpi

test: all
	./build/test_thermal
	python3 tests/test_integration.py

clean:
	rm -rf build
