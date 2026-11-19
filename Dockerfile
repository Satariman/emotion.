FROM mcr.microsoft.com/dotnet/sdk:10.0-noble@sha256:cf3f65c82e25016f002204a1940137934f5a368b4fa7084b6b744b08a4832eff AS build
WORKDIR /src
COPY global.json .
COPY src/Helpdesk.Api/*.csproj src/Helpdesk.Api/packages.lock.json src/Helpdesk.Api/
RUN dotnet restore src/Helpdesk.Api --locked-mode
COPY src/Helpdesk.Api/*.cs src/Helpdesk.Api/appsettings.json src/Helpdesk.Api/
RUN dotnet publish src/Helpdesk.Api --no-restore -c Release -o /out && mkdir /store

FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled@sha256:9ff147edbb811d8943cef69d05ede5b54f1420e90e3485e2a09150b7ebc0a832
WORKDIR /app
COPY --from=build --chown=app:app /store /data
COPY --from=build /out .
ENV HELPDESK_DATA_PATH=/data/store.json
USER app
EXPOSE 8080
ENTRYPOINT ["dotnet", "Helpdesk.Api.dll"]
