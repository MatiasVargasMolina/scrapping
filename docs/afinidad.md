# Afinidad entre árboles de etiquetas

El comparador responde a una pregunta concreta. ¿Cuánto se parecen dos jerarquías si una tienda cambia el orden de las categorías, repite una etiqueta o mueve un producto a otra rama?

## Probar un cambio de categoría

Estos archivos JSON en UTF-8 se incluyen en [ejemplos](../ejemplos). En `a.json` las pastillas cuelgan de frenos.

```json
{
  "etiqueta": "Auto",
  "hijos": [
    {"etiqueta": "Frenos", "hijos": [{"etiqueta": "Pastillas"}]},
    {"etiqueta": "Motor"}
  ]
}
```

En `b.json` el mismo producto aparece bajo motor.

```json
{
  "etiqueta": "Auto",
  "hijos": [
    {"etiqueta": "Frenos"},
    {"etiqueta": "Motor", "hijos": [{"etiqueta": "Pastillas"}]}
  ]
}
```

```powershell
catalogo afinidad ejemplos/a.json ejemplos/b.json
```

```json
{"etiquetas": 1.0, "relaciones": 0.5, "rutas": 0.0, "afinidad": 0.5}
```

Cada nodo tiene una `etiqueta` de texto no vacío y una lista opcional de `hijos`. Se exige una raíz. Si se usa la función de Python, cada aparición de una etiqueta debe tener su propio objeto. Se rechazan los ciclos y los nodos compartidos. Los campos adicionales, como precio, SKU o atributos HTML, quedan fuera de la comparación.

## Cómo se calcula

El recorrido en profundidad (DFS) mantiene la ruta desde la raíz. Normaliza el texto mediante Unicode NFKC, `casefold` y unificación de espacios. Conserva los acentos. El orden de los hermanos es irrelevante. Cada repetición cuenta.

Para cada rasgo se calcula el índice de Jaccard de multiconjuntos. Si una clave aparece tres veces en un árbol y dos en el otro, aporta dos coincidencias sobre tres apariciones posibles. Se suman los mínimos de todas las claves y se dividen por la suma de los máximos.

| Variable | Qué cuenta | Resultado del ejemplo |
| --- | --- | --- |
| E | Todas las etiquetas, incluida la raíz | Las mismas cuatro etiquetas dan 4/4 |
| R | Pares dirigidos de padre a hijo | Dos enlaces de la raíz en común dan 2/4 |
| C | Caminos completos de raíz a hoja | Ninguno de los cuatro caminos coincide, 0/4 |

La afinidad es la media ponderada `(wE·E + wR·R + wC·C) / (wE + wR + wC)`. Los pesos iniciales son iguales porque aún faltan ejemplos clasificados por personas. Si ambos árboles constan solo de la raíz, `relaciones` devuelve `null` y se excluye su peso. Los pesos deben ser finitos y no negativos, y al menos uno debe ser positivo entre las métricas aplicables.

Para dar el doble de importancia al camino completo, ejecuta `catalogo afinidad ejemplos/a.json ejemplos/b.json --pesos 1 1 2`. En el ejemplo, el resultado baja de 0,5 a 0,375. El cambio penaliza más la diferencia de categoría.

## Qué significa el resultado

La escala va de 0 a 1. Un 0,5 expresa similitud según los rasgos elegidos. Para decidir si dos repuestos son equivalentes se necesitan también datos como códigos OEM, modelo y año. Incluso un 1 puede ocultar diferencias si dos nodos hermanos tienen el mismo nombre y se reparten las mismas hojas de formas distintas.

- **Para calibrar**, reúne pares equivalentes y diferentes revisados a mano, incluidos casos con nombres parecidos. Reserva algunas tiendas completas para la evaluación final. Ajusta pesos y umbral en las demás tiendas, midiendo precisión y exhaustividad. Prioriza precisión si una coincidencia falsa fusionaría fichas incorrectas y deja los casos dudosos para revisión.
- **Si importa el orden**, por ejemplo en un árbol de etiquetas HTML (DOM), considera distancia de edición de árboles ordenados, como Zhang–Shasha. Cuenta inserciones, eliminaciones y cambios de etiqueta con costes explícitos. La versión actual recibe árboles JSON ya construidos. Comparar HTML requeriría primero convertirlo al esquema de nodos y definir qué etiquetas o atributos conservar.
- **Para comprobar igualdad estructural exacta** en árboles sin orden, se pueden comparar firmas canónicas de subárboles, construidas desde las hojas y ordenando las firmas de los hijos en cada nodo.

El DFS visita cada nodo una vez. Al almacenar y comparar los caminos completos se añade un coste proporcional a la suma de sus longitudes, que puede ser alto en árboles profundos con muchas hojas.
