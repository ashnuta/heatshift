#pragma once
#include "thermal.hpp"
#include <array>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <numeric>
#include <random>
#include <string>
#include <tuple>

namespace hs {
constexpr int slots = 144;
constexpr double slot_seconds = 300.0;
constexpr double threshold = 32.0;
constexpr double idle_watts = 350.0;
constexpr double active_watts = 1600.0; // added to idle, per occupied rack
const std::array<std::string,3> scenarios = {"normal", "heatwave", "cooling_failure"};
const std::array<std::string,3> policies = {"immediate", "carbon", "carbon_thermal"};
struct Job { int id, release, duration, deadline, start=-1, finish=-1, rack=-1; };
struct Rack { std::vector<int> cells; int job=-1; };
struct Metrics {
    int jobs=0, completed=0, on_time=0, missed=0, unfinished=0;
    double work_kwh=0, it_kwh=0, cooling_kwh=0, carbon_kg=0, peak_c=22;
    double hot_area_hours=0, delay_minutes=0;
};
inline double carbon(int slot) {
    const double h = (slot+0.5)/12.0;
    return 360.0-190.0*std::exp(-0.5*std::pow((h-6.0)/1.35,2))
           + 50.0*std::exp(-0.5*std::pow((h-10.5)/1.0,2));
}
inline double supply_temperature(int scenario, int slot) {
    const double h=(slot+0.5)/12.0;
    return 22.0 + (scenario==1 ? 7.0*std::exp(-0.5*std::pow((h-6.0)/1.5,2)) : 0.0);
}
inline double cop(int scenario, int slot) {
    // Deliberately simple electrical cooling model, not calibrated equipment data.
    const double heat = supply_temperature(scenario,slot)-22.0;
    return 3.5 - 0.12*heat;
}
inline double cooling_factor(int scenario, int slot, double x) {
    if (scenario==2 && slot>=48 && slot<96 && x<4.0) return 0.20;
    if (scenario==1) return 1.0 - 0.035*(supply_temperature(scenario,slot)-22.0);
    return 1.0;
}
inline std::vector<Job> workload(unsigned seed) {
    std::mt19937 random(seed);
    std::vector<Job> jobs;
    for (int id=0; id<420; ++id) {
        const int release=int(random()%97), duration=2+int(random()%4);
        const int deadline=std::min(slots, release+18+int(random()%19));
        jobs.push_back({id,release,duration,deadline});
    }
    return jobs;
}
inline std::vector<Rack> make_racks(const Grid& g) {
    std::vector<Rack> racks(24);
    // Six columns by four rows. Identical physical 0.8m x 0.8m footprints.
    for(int row=0; row<4; ++row) for(int col=0; col<6; ++col) {
        auto& rack=racks[row*6+col];
        const double cx=1.0+2*col, cy=1.0+2*row;
        for(int y=0;y<g.ny;++y) for(int x=0;x<g.nx;++x)
            if(std::abs((x+0.5)*g.dx()-cx)<0.4 && std::abs((y+0.5)*g.dy()-cy)<0.4)
                rack.cells.push_back(y*g.nx+x);
        if(rack.cells.empty()) throw std::invalid_argument("grid too coarse to resolve racks");
    }
    return racks;
}
inline double rack_temperature(const Grid& g, const Rack& rack) {
    double maximum=-1e30;
    for(int i:rack.cells) maximum=std::max(maximum,g.temperature[i]);
    return maximum;
}
inline void environment(Grid& g,int scenario,int slot) {
    g.supply=supply_temperature(scenario,slot);
    for(int y=0;y<g.ny;++y) for(int x=0;x<g.nx;++x)
        g.cooling[y*g.nx+x]=cooling_factor(scenario,slot,(x+0.5)*g.dx());
}
inline double extracted_watts(const Grid& g) {
    double sum=0;
    for(size_t i=0;i<g.temperature.size();++i)
        sum+=g.conductance*g.cooling[i]*(g.temperature[i]-g.supply)*g.area();
    return sum;
}
inline double hot_area(const Grid& g) {
    return std::count_if(g.temperature.begin(),g.temperature.end(),
        [](double t){return t>threshold;})*g.area();
}
inline void frame(std::ofstream& out,const Grid& g,int slot) {
    out<<slot;
    for(double t:g.temperature) out<<','<<t;
    out<<'\n';
}

inline Metrics simulate(int scenario,int policy,unsigned seed,int nx,int ny,int threads,
                        double requested_dt,const std::filesystem::path& directory,bool write) {
    Grid grid(nx,ny);
    auto racks=make_racks(grid);
    auto jobs=workload(seed);
    Metrics m; m.jobs=int(jobs.size());
    std::ofstream trace,frames;
    if(write) {
        std::filesystem::create_directories(directory);
        trace.open(directory/"trace.csv"); frames.open(directory/"frames.csv");
        if(!trace || !frames) throw std::runtime_error("cannot open simulation output");
        trace<<std::setprecision(12);
        frames<<std::setprecision(9);
        trace<<"hour,carbon_g_kwh,supply_c,active_jobs,completed,peak_c,hot_area_m2,it_kw,cooling_kw,cumulative_carbon_kg\n";
        frames<<"slot"; for(int i=0;i<nx*ny;++i) frames<<",T"<<i; frames<<'\n';
        frame(frames,grid,0);
    }
    int round_robin=0;
    for(int slot=0;slot<slots;++slot) {
        for(auto& rack:racks) if(rack.job>=0 && jobs[rack.job].finish==slot) rack.job=-1;
        environment(grid,scenario,slot);
        std::vector<int> pending;
        for(const auto& job:jobs) if(job.release<=slot && job.start<0) pending.push_back(job.id);
        std::sort(pending.begin(),pending.end(),[&](int a,int b){
            return std::tie(jobs[a].deadline,jobs[a].id)<std::tie(jobs[b].deadline,jobs[b].id);
        });
        for(int id:pending) {
            auto& job=jobs[id];
            const int latest=job.deadline-job.duration;
            const bool urgent=slot>=latest;
            if(policy!=0 && !urgent) {
                double best=carbon(slot);
                for(int s=slot+1;s<=latest;++s) best=std::min(best,carbon(s));
                if(carbon(slot)>best+15.0) continue;
            }
            int chosen=-1;
            double best_score=std::numeric_limits<double>::infinity();
            for(int offset=0;offset<24;++offset) {
                int r=(round_robin+offset)%24;
                if(racks[r].job>=0) continue;
                if(policy<2) {chosen=r;break;}
                double local_cooling=0;
                for(int cell:racks[r].cells) local_cooling+=grid.cooling[cell];
                local_cooling/=racks[r].cells.size();
                const double score=rack_temperature(grid,racks[r])+2.0*(1/local_cooling-1);
                if(score<best_score) {best_score=score;chosen=r;}
            }
            if(chosen<0) continue;
            // Soft guard only: latest-start jobs override it; no hidden dropped work.
            if(policy==2 && !urgent && rack_temperature(grid,racks[chosen])>=threshold-1) continue;
            job.start=slot; job.finish=slot+job.duration; job.rack=chosen;
            racks[chosen].job=id; round_robin=(chosen+1)%24;
        }
        std::fill(grid.source.begin(),grid.source.end(),0.0);
        int active=0;
        double power=0;
        for(const auto& rack:racks) {
            const bool occupied=rack.job>=0;
            active+=occupied;
            const double watts=idle_watts+(occupied?active_watts:0.0);
            power+=watts;
            for(int cell:rack.cells) grid.source[cell]+=watts/(rack.cells.size()*grid.area());
        }
        // Check requested dt rather than silently accepting an unstable input.
        if(requested_dt>grid.stable_dt()*(1+1e-12)) throw std::invalid_argument("--dt violates thermal stability bound; reduce --dt");
        // At most 15 simulated seconds between measurements; energy/threshold
        // diagnostics are trapezoidal. Exact integration of source is separate.
        const int chunks=20;
        double cooling_j=0, hot_integral=0;
        for(int chunk=0;chunk<chunks;++chunk) {
            const double duration=slot_seconds/chunks;
            const int nstep=int(std::ceil(duration/requested_dt));
            const double dt=duration/nstep;
            const double before=std::max(0.0,extracted_watts(grid));
            const double hot_before=hot_area(grid);
            grid.advance(nstep,dt,threads);
            cooling_j+=0.5*(before+std::max(0.0,extracted_watts(grid)))*duration/cop(scenario,slot);
            hot_integral+=0.5*(hot_before+hot_area(grid))*duration;
            m.peak_c=std::max(m.peak_c,grid.peak());
        }
        const double it=power*slot_seconds/3.6e6, cooling=cooling_j/3.6e6;
        m.it_kwh+=it; m.work_kwh+=active*active_watts*slot_seconds/3.6e6;
        m.cooling_kwh+=cooling; m.carbon_kg+=(it+cooling)*carbon(slot)/1000;
        m.hot_area_hours+=hot_integral/3600;
        int completed=0;
        for(const auto& job:jobs) completed+=(job.start>=0 && job.finish<=slot+1);
        if(write) {
            trace<<(slot+1)/12.0<<','<<carbon(slot)<<','<<grid.supply<<','<<active<<','<<completed<<','
                 <<grid.peak()<<','<<hot_area(grid)<<','<<power/1000<<','<<cooling*12<<','<<m.carbon_kg<<'\n';
            if((slot+1)%3==0) frame(frames,grid,slot+1);
        }
    }
    double delays=0;
    for(const auto& job:jobs) {
        const bool done=job.start>=0 && job.finish<=slots;
        m.completed+=done; m.on_time+=(done && job.finish<=job.deadline);
        m.missed+=(job.finish<0 || job.finish>job.deadline);
        m.unfinished+=!done;
        if(job.start>=0) delays+=(job.start-job.release)*5.0;
    }
    const int started=std::count_if(jobs.begin(),jobs.end(),[](const Job& j){return j.start>=0;});
    m.delay_minutes=started ? delays/started : 0;
    if(write) {
        std::ofstream out(directory/"jobs.csv");
        out<<"id,release_slot,duration_slots,deadline_slot,start_slot,finish_slot,rack\n";
        for(const auto& j:jobs) out<<j.id<<','<<j.release<<','<<j.duration<<','<<j.deadline<<','<<j.start<<','<<j.finish<<','<<j.rack<<'\n';
    }
    return m;
}
}
