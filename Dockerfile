FROM mcr.microsoft.com/dotnet/sdk:10.0.405-noble@sha256:aff8e56307cc2389d1b07d60a2d9512402361d445be6e24630e1edf89ae50bcd AS build
WORKDIR /src
COPY global.json .
COPY src/Helpdesk.Api/*.csproj src/Helpdesk.Api/packages.lock.json src/Helpdesk.Api/
RUN dotnet restore src/Helpdesk.Api --locked-mode
COPY src/Helpdesk.Api/*.cs src/Helpdesk.Api/appsettings.json src/Helpdesk.Api/
RUN dotnet publish src/Helpdesk.Api --no-restore -c Release -o /out && mkdir /store

FROM mcr.microsoft.com/dotnet/aspnet:10.0.16-noble@sha256:e4f02c02f087efd118ac2d279306df7ef2c686945dd9e42e53a5666564830cd7
# USN-9730-1: the .NET 10.0.16 image still ships the previous glibc release.
USER root
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade libc6=2.39-0ubuntu8.13 \
    && rm -rf /var/lib/apt/lists/*
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=true
WORKDIR /app
COPY --from=build --chown=app:app /store /data
COPY --from=build /out .
ENV HELPDESK_DATA_PATH=/data/store.json
USER app
EXPOSE 8080
ENTRYPOINT ["dotnet", "Helpdesk.Api.dll"]
