#include "../src/thermal.hpp"
#include <iostream>
#include <numeric>

void require(bool condition,const char* message) {
    if(!condition) throw std::runtime_error(message);
}
double cooling_error(double dt) {
    hs::Grid g(24,16);
    std::fill(g.temperature.begin(),g.temperature.end(),30.0);
    std::fill(g.source.begin(),g.source.end(),200.0);
    g.advance(int(std::round(100/dt)),dt,1);
    const double equilibrium=24.0;
    const double exact=equilibrium+(30-equilibrium)*std::exp(-0.005*100);
    return std::abs(g.temperature[0]-exact);
}
double diffusion_error(int nx,int ny) {
    hs::Grid g(nx,ny);g.conductance=0;
    const double pi=std::acos(-1.0),time=100,dt=0.01;
    for(int y=0;y<ny;++y) for(int x=0;x<nx;++x)
        g.temperature[y*nx+x]=22+std::cos(pi*(x+0.5)/nx)*std::cos(pi*(y+0.5)/ny);
    g.advance(int(time/dt),dt,1);
    const double decay=std::exp(-g.alpha*pi*pi*(1/(g.width*g.width)+1/(g.height*g.height))*time);
    double error=0;
    for(int y=0;y<ny;++y) for(int x=0;x<nx;++x) {
        const double exact=22+decay*std::cos(pi*(x+0.5)/nx)*std::cos(pi*(y+0.5)/ny);
        error=std::max(error,std::abs(g.temperature[y*nx+x]-exact));
    }
    return error;
}
int main() {
    try {
        hs::Grid g(48,32);
        std::fill(g.temperature.begin(),g.temperature.end(),22.0);
        g.advance(50,0.5,1);
        require(g.peak()==22.0,"equilibrium must be stationary");
        std::cout<<"PASS: uniform equilibrium\n";
        double coarse=cooling_error(1.0),fine=cooling_error(0.5);
        require(fine<0.51*coarse && fine>0.48*coarse,"Euler convergence must be first order");
        std::cout<<"PASS: analytic cooling solution and temporal convergence\n";
        double spatial_coarse=diffusion_error(24,16),spatial_fine=diffusion_error(48,32);
        require(spatial_coarse/spatial_fine>3.8 && spatial_coarse/spatial_fine<4.2,"spatial diffusion convergence must be second order");
        std::cout<<"PASS: analytic diffusion mode and spatial convergence\n";
        hs::Grid a(48,32);a.conductance=0;
        for(int i=0;i<48*32;++i) a.temperature[i]=20+std::sin(i*0.14);
        const double sum=std::accumulate(a.temperature.begin(),a.temperature.end(),0.0);
        a.advance(100,0.5,1);
        require(std::abs(std::accumulate(a.temperature.begin(),a.temperature.end(),0.0)-sum)<1e-8,"insulated diffusion must conserve heat");
        require(a.peak()<=21.0,"diffusion must not create new maxima");
        std::cout<<"PASS: insulated heat conservation and maximum principle\n";
        hs::Grid serial(48,32);
        for(int i=0;i<48*32;++i) {serial.temperature[i]=25+std::sin(i*0.1);serial.source[i]=100+(i%17);}
        hs::Grid threaded=serial;
        serial.advance(60,0.5,1);threaded.advance(60,0.5,4);
        require(serial.temperature==threaded.temperature,"OpenMP output must match serial cell values exactly");
        std::cout<<"PASS: serial/OpenMP equality\n";
        hs::Grid source(24,16);source.conductance=0;
        std::fill(source.source.begin(),source.source.end(),500.0);
        source.advance(40,0.5,1);
        require(std::abs(source.peak()-(22+500*20/source.capacity))<1e-10,"source energy must equal stored thermal energy");
        std::cout<<"PASS: heat-source energy balance\n";
        hs::Grid unstable(48,32);bool rejected=false;
        try{unstable.advance(2,2*unstable.stable_dt(),1);}catch(const std::invalid_argument&){rejected=true;}
        require(rejected,"unstable dt must be rejected");
        std::cout<<"PASS: unstable timestep rejection\n";
    } catch(const std::exception& error) {std::cerr<<error.what()<<'\n';return 1;}
}
