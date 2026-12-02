#include "simulation.hpp"
#include <chrono>
#include <iostream>
#include <sstream>
#ifdef HEATSHIFT_MPI
#include <mpi.h>
#endif
#ifdef _OPENMP
#include <omp.h>
#endif

int main(int argc,char** argv) {
    int rank=0,ranks=1;
#ifdef HEATSHIFT_MPI
    int provided;
    MPI_Init_thread(&argc,&argv,MPI_THREAD_FUNNELED,&provided);
    MPI_Comm_rank(MPI_COMM_WORLD,&rank); MPI_Comm_size(MPI_COMM_WORLD,&ranks);
    if(provided<MPI_THREAD_FUNNELED) MPI_Abort(MPI_COMM_WORLD,1);
#endif
    int rc=0;
    try {
        int nx=48,ny=32,threads=1,steps=400;
        double dt=1.0;
        unsigned seed=7;
        int seed_count=1;
        bool bench=false,write=true;
        std::filesystem::path output="results/run";
        for(int i=1;i<argc;++i) {
            const std::string arg=argv[i];
            auto value=[&](){if(i+1>=argc) throw std::invalid_argument("missing value for "+arg);return std::string(argv[++i]);};
            if(arg=="--nx") nx=std::stoi(value());
            else if(arg=="--ny") ny=std::stoi(value());
            else if(arg=="--threads") threads=std::stoi(value());
            else if(arg=="--seed") seed=unsigned(std::stoul(value()));
            else if(arg=="--seed-count") seed_count=std::stoi(value());
            else if(arg=="--dt") dt=std::stod(value());
            else if(arg=="--steps") steps=std::stoi(value());
            else if(arg=="--out") output=value();
            else if(arg=="--benchmark") bench=true;
            else if(arg=="--no-traces") write=false;
            else if(arg=="--help") {
                if(rank==0) std::cout<<"HeatShift: --out DIR --nx 48 --ny 32 --threads 1 --seed 7 --seed-count 1 --dt 1 [--no-traces]\n"
                    <<"Kernel benchmark: --benchmark --nx 768 --ny 512 --steps 400 --threads N --out DIR\n";
#ifdef HEATSHIFT_MPI
                MPI_Finalize();
#endif
                return 0;
            }
            else throw std::invalid_argument("unknown option: "+arg);
        }
        if(nx<12 || ny<8 || nx>4096 || ny>4096 || threads<1 || seed_count<1 || seed_count>1000 || steps<1 || !(dt>0) || !std::isfinite(dt))
            throw std::invalid_argument("invalid grid, threads, seed count, steps, or timestep");
#ifndef _OPENMP
        if(threads!=1) throw std::invalid_argument("this build has no OpenMP; use --threads 1");
#else
        omp_set_dynamic(0);
#endif
        std::filesystem::create_directories(output);
        if(bench) {
            if(ranks!=1) throw std::invalid_argument("kernel benchmark requires one MPI rank");
            hs::Grid g(nx,ny);
            for(int y=0;y<ny;++y) for(int x=0;x<nx;++x) {
                g.temperature[y*nx+x]=24+std::sin(6.283185307179586*(x+0.5)/nx)*std::cos(6.283185307179586*(y+0.5)/ny);
                g.source[y*nx+x]=300.0;
            }
            const double safe_dt=0.8*g.stable_dt();
            g.advance(5,safe_dt,threads);
            auto start=std::chrono::steady_clock::now();
            g.advance(steps,safe_dt,threads);
            double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            std::ofstream file(output/"benchmark.csv");
            if(!file) throw std::runtime_error("cannot open benchmark output");
            file<<std::setprecision(15)<<"nx,ny,steps,threads,seconds,cell_updates_per_second,checksum\n"<<nx<<','<<ny<<','<<steps<<','<<threads<<','<<seconds<<','
                <<double(nx)*ny*steps/seconds<<','<<std::accumulate(g.temperature.begin(),g.temperature.end(),0.0)<<'\n';
            std::cout<<"Kernel: "<<seconds<<" s; "<<threads<<" thread(s)\n";
        } else {
            std::vector<double> packed(seed_count*9*15,0),combined(packed.size(),0);
#ifdef HEATSHIFT_MPI
            MPI_Barrier(MPI_COMM_WORLD);
#endif
            const auto start=std::chrono::steady_clock::now();
            for(int task=rank;task<seed_count*9;task+=ranks) {
                const int s=task/9, scenario=(task%9)/3, policy=task%3;
                const auto dir=output/("seed_"+std::to_string(seed+s))/(hs::scenarios[scenario]+"_"+hs::policies[policy]);
                auto m=hs::simulate(scenario,policy,seed+s,nx,ny,threads,dt,dir,write);
                const std::array<double,15> values={double(m.jobs),double(m.completed),double(m.on_time),double(m.missed),double(m.unfinished),
                    m.work_kwh,m.it_kwh,m.cooling_kwh,m.carbon_kg,m.peak_c,m.hot_area_hours,m.delay_minutes,double(rank),double(nx),double(ny)};
                std::copy(values.begin(),values.end(),packed.begin()+task*15);
            }
#ifdef HEATSHIFT_MPI
            MPI_Reduce(packed.data(),combined.data(),int(packed.size()),MPI_DOUBLE,MPI_SUM,0,MPI_COMM_WORLD);
#else
            combined=packed;
#endif
            const double local_seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            double wall_seconds=local_seconds;
#ifdef HEATSHIFT_MPI
            MPI_Reduce(&local_seconds,&wall_seconds,1,MPI_DOUBLE,MPI_MAX,0,MPI_COMM_WORLD);
#endif
            if(rank==0) {
                std::ofstream summary(output/"summary.csv");
                if(!summary) throw std::runtime_error("cannot open summary output");
                summary<<std::setprecision(14)<<"seed,scenario,policy,jobs,completed,on_time,missed_deadlines,unfinished,work_kwh,it_kwh,cooling_kwh,carbon_kg,peak_c,hot_area_hours,mean_start_delay_minutes,rank,nx,ny\n";
                for(int task=0;task<seed_count*9;++task) {
                    summary<<seed+task/9<<','<<hs::scenarios[(task%9)/3]<<','<<hs::policies[task%3];
                    for(int k=0;k<15;++k) summary<<','<<combined[task*15+k];
                    summary<<'\n';
                }
                std::ofstream meta(output/"run.json");
                meta<<std::setprecision(14)<<"{\n  \"schema\": 1,\n  \"nx\": "<<nx<<", \"ny\": "<<ny<<", \"dt_s\": "<<dt
                    <<",\n  \"seed\": "<<seed<<", \"seed_count\": "<<seed_count<<", \"threads_per_rank\": "<<threads
                    <<", \"mpi_ranks\": "<<ranks<<",\n  \"wall_seconds\": "<<wall_seconds
                    <<",\n  \"compiler\": \""<<__VERSION__<<"\",\n  \"synthetic_data\": true, \"trace_files\": "<<(write?"true":"false")<<"\n}\n";
                std::cout<<"Completed "<<seed_count*9<<" cases in "<<wall_seconds<<" s; results: "<<output<<'\n';
            }
        }
    } catch(const std::exception& error) {
        std::cerr<<"HeatShift error: "<<error.what()<<'\n';rc=1;
#ifdef HEATSHIFT_MPI
        MPI_Abort(MPI_COMM_WORLD,rc);
#endif
    }
#ifdef HEATSHIFT_MPI
    MPI_Finalize();
#endif
    return rc;
}
