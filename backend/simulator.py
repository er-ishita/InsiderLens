from pydantic import BaseModel, Field


class Simulation(BaseModel):
    incident_id: int
    minutes: int = Field(30, ge=1, le=120)
    delay: int = Field(1, ge=0, le=120)
    remaining_mb: float = Field(20000, ge=0, le=1e9)
    security: int = Field(70, ge=0, le=100)
    rate: float | None = Field(None, ge=0, le=1e8)


def project(snapshot, config):
    rate = snapshot['download_mb'] / 10 if config.rate is None else config.rate
    sensitivity = snapshot['sensitive_files'] / max(1, snapshot['files_accessed'])
    weight = config.security / 100
    policies = [('No intervention', 0, 0, 0), ('Force reauthentication', 2, .72, 15),
                ('Restrict downloads', 1, .97, 35), ('Temporary isolation', 0, 1, 95)]
    outcomes = []
    for name, latency, effectiveness, disruption in policies:
        delay = config.delay + latency if effectiveness else config.minutes
        timeline = [round(min(config.remaining_mb, rate * (minute - max(0, minute - delay) * effectiveness)), 2)
                    for minute in range(config.minutes + 1)]
        baseline = outcomes[0]['exposure'] if outcomes else timeline[-1]
        prevented = 1 - timeline[-1] / baseline if baseline else 0
        active = max(0, 1 - delay / config.minutes)
        coverage = .2 + .8 * sensitivity if name == 'Restrict downloads' else 1
        residual = snapshot['risk_score'] * (1 - effectiveness * active * coverage)
        cost = disruption * active
        security_loss = (residual + (100 * (1 - prevented) * sensitivity if baseline else 0)) / (1 + (sensitivity if baseline else 0))
        outcomes.append(dict(name=name, timeline=timeline, exposure=timeline[-1],
            containment=delay if effectiveness and delay < config.minutes else None,
            effectiveness=round(effectiveness * 100), prevented=round(100 * prevented, 1),
            residual=round(residual, 1), disruption=round(cost, 1),
            loss=round(weight * security_loss + (1 - weight) * cost, 3)))
    best = min(outcomes, key=lambda outcome: outcome['loss'])
    return dict(snapshot=snapshot, config=config.model_dump(), rate=rate, outcomes=outcomes,
                recommendation=best['name'], reason=f"Lowest weighted loss ({best['loss']}) at {config.security}% security: "
                f"{best['prevented']}% less additional exposure, {best['residual']} residual risk and {best['disruption']} disruption.")
