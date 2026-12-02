"""Umbrales de la capa de decisión. Protegido por hook: solo se cambia por diff revisado."""
TAU_AUTO = 0.90   # p >= TAU_AUTO -> borrador listo, revisión rápida
TAU_REV = 0.60    # TAU_REV <= p < TAU_AUTO -> revisión humana completa
# p < TAU_REV -> escalar al administrador
TAU_CLASIFICACION = 0.70   # clasificación de correo con confianza menor -> "dudoso" (revisión humana)
