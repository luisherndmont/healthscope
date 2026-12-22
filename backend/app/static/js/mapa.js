// ------------------------------------------------------------------
// Mapa por comunidades: petición, dibujo en SVG, leyenda, ranking y tooltip.
// Se carga antes que app.js y usa sus utilidades (estado, pedir, crear, porId, mostrarAviso…)
// solo dentro de las funciones, es decir, cuando app.js ya se ha ejecutado.
// ------------------------------------------------------------------

// Lo que se puede colorear. La clave es el nombre del campo en la respuesta de /mapa
const METRICAS = {
  tasa_estandarizada: { nombre: "Tasa estandarizada por edad", esTasa: true },
  tasa_bruta: { nombre: "Tasa bruta", esTasa: true },
  defunciones: { nombre: "Defunciones", esTasa: false }
};

const mapa = {
  metrica: "tasa_estandarizada",
  respuesta: null,       // última respuesta de /mapa pintada
  seleccion: null,       // código de la comunidad elegida con clic o Enter
  conTooltip: null,      // código de la comunidad que muestra el tooltip
  formas: new Map(),     // código -> grupo SVG de la comunidad
  ultimaPeticion: 0      // si el usuario cambia rápido de filtro, solo pintamos la última
};

// ------------------------------------------------------------------
// Año del mapa: mientras no se elija otro, es el último del rango de filtros
// ------------------------------------------------------------------
function anioDelMapa() {
  return estado.anioMapa ?? estado.hasta;
}

// Guardar null cuando coincide con el final del rango hace que el mapa lo siga si cambia
function normalizarAnioMapa(anio, hasta) {
  return anio === hasta ? null : anio;
}

function pintarControlesMapa() {
  const anio = anioDelMapa();
  porId("anio-mapa").value = anio;
  porId("texto-anio-mapa").textContent = anio;
  porId("deslizador-mapa").style.setProperty("--fin", (anio - ANIO_MIN) / (ANIO_MAX - ANIO_MIN));
  porId("mapa-cautela").hidden = mapa.metrica !== "defunciones";
}

// ------------------------------------------------------------------
// Valores y textos
// ------------------------------------------------------------------

// Un null de la API significa «sin dato»: nunca se convierte en 0
function escribirValor(fila, metrica) {
  const valor = fila[metrica];
  if (valor === null) return "sin dato";
  return METRICAS[metrica].esTasa ? formatearTasa(valor) : ENTERO.format(valor);
}

// "Tasa bruta (defunciones por 100.000 habitantes)": la unidad de las tasas la da la API
function escribirTituloConUnidad(metrica) {
  const { nombre, esTasa } = METRICAS[metrica];
  return esTasa ? nombre + " (" + mapa.respuesta.unidad + ")" : "Número de defunciones";
}

function escribirAvisoPocas() {
  return "Menos de " + mapa.respuesta.umbral_defunciones + " defunciones: la tasa es poco fiable.";
}

// Descripción completa de una comunidad para lectores de pantalla
function describirComunidad(fila) {
  const { nombre, esTasa } = METRICAS[mapa.metrica];
  const hayUnidad = esTasa && fila[mapa.metrica] !== null;
  return fila.territorio + ". " + nombre + ": " + escribirValor(fila, mapa.metrica) +
    (hayUnidad ? " " + mapa.respuesta.unidad : "") + "." +
    (fila.pocas_defunciones ? " " + escribirAvisoPocas() : "") +
    (fila.codigo === mapa.seleccion ? " Seleccionada." : "");
}

// ------------------------------------------------------------------
// Escala de color: del mínimo al máximo de la métrica
// ------------------------------------------------------------------

// Una tasa calculada con pocas defunciones puede ser muy alta o muy baja por azar y dejaría
// a las demás casi del mismo color. Por eso el mínimo y el máximo salen solo de las
// comunidades fiables. Si no hay ninguna, se usan todas las que tengan valor
function calcularEscala(datos, metrica) {
  const conValor = datos.filter(fila => fila[metrica] !== null);
  const fiables = conValor.filter(fila => !fila.pocas_defunciones);
  const valores = (fiables.length ? fiables : conValor).map(fila => fila[metrica]);
  if (!valores.length) return null;
  return {
    minimo: Math.min(...valores),
    maximo: Math.max(...valores),
    excluyePocas: fiables.length > 0 && datos.some(fila => fila.pocas_defunciones)
  };
}

// Posición de un valor en la escala, siempre entre 0 y 1: las comunidades que no cuentan para
// la escala pueden quedar fuera de ella y llevan el color del extremo más cercano
function situarEnEscala(valor, { minimo, maximo }) {
  // Con un solo valor en la escala no se puede dividir: ese valor lleva el color más claro
  if (maximo === minimo) return valor > maximo ? 1 : 0;
  return Math.min(1, Math.max(0, (valor - minimo) / (maximo - minimo)));
}

// El color lo mezcla el CSS a partir de --t, así cambia solo entre modo claro y oscuro
function colorear(elemento, valor, escala) {
  elemento.classList.toggle("sin-dato", valor === null);
  elemento.style.setProperty("--t", valor === null ? "0%" : situarEnEscala(valor, escala) * 100 + "%");
}

// ------------------------------------------------------------------
// Dibujo del mapa. Se hace una sola vez; después solo cambian los colores
// ------------------------------------------------------------------
function crearSvg(etiqueta, atributos = {}, texto = "") {
  const elemento = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  for (const [nombre, valor] of Object.entries(atributos)) elemento.setAttribute(nombre, valor);
  if (texto) elemento.textContent = texto;
  return elemento;
}

// De longitud y latitud a coordenadas del dibujo. En la latitud de España un grado de
// longitud mide menos que uno de latitud: el coseno de 40° lo corrige. 1 grado = 100 unidades
function proyectar([lon, lat]) {
  return [lon * Math.cos(40 * Math.PI / 180) * 100, -lat * 100];
}

// Todos los anillos de una geometría, sea Polygon o MultiPolygon, ya proyectados
function leerAnillos({ type, coordinates }) {
  const poligonos = type === "MultiPolygon" ? coordinates : [coordinates];
  return poligonos.flat().map(anillo => anillo.map(proyectar));
}

// Los anillos pasan a ser un único trazado: "M x,y L x,y … Z M …"
function crearTrazado(anillos) {
  return anillos.map(anillo =>
    "M" + anillo.map(([x, y]) => x.toFixed(1) + "," + y.toFixed(1)).join("L") + "Z").join("");
}

function calcularCentro(puntos) {
  const media = eje => puntos.reduce((suma, punto) => suma + punto[eje], 0) / puntos.length;
  return [media(0), media(1)];
}

// Rectángulo que contiene todos los puntos, con un margen alrededor
function calcularEncuadre(puntos, margen) {
  const [xs, ys] = [puntos.map(punto => punto[0]), puntos.map(punto => punto[1])];
  const [x, y] = [Math.min(...xs) - margen, Math.min(...ys) - margen];
  return [x, y, Math.max(...xs) + margen - x, Math.max(...ys) + margen - y].map(Math.round).join(" ");
}

// Una comunidad es un grupo con su trazado y, si es muy pequeña, un círculo y su nombre
function crearForma({ properties, geometry }) {
  const anillos = leerAnillos(geometry);
  const grupo = crearSvg("g", { class: "comunidad", tabindex: "0", role: "img", "data-codigo": properties.codigo });
  grupo.append(crearSvg("path", { d: crearTrazado(anillos) }));
  if (properties.marcador) {
    const [cx, cy] = calcularCentro(anillos.flat());
    grupo.append(
      crearSvg("circle", { class: "marcador", cx, cy }),
      crearSvg("circle", { class: "zona-pulsable", cx, cy }),
      crearSvg("text", { class: "mapa-texto", x: cx, y: cy, "aria-hidden": "true" }, properties.nombre)
    );
  }
  conectarForma(grupo, properties.codigo);
  return grupo;
}

// Marco de Canarias, que en el mapa está desplazada
function crearRecuadroCanarias([minLon, minLat, maxLon, maxLat]) {
  const [x, y] = proyectar([minLon, maxLat]);
  const [x2, y2] = proyectar([maxLon, minLat]);
  return [
    crearSvg("rect", { class: "recuadro", x, y, width: x2 - x, height: y2 - y }),
    crearSvg("text", { class: "mapa-texto texto-canarias", x, y }, "Canarias (desplazada)")
  ];
}

// Trama de rayas para las comunidades sin dato
function crearTrama() {
  const definiciones = crearSvg("defs");
  const trama = crearSvg("pattern", {
    id: "trama-sin-dato", width: 14, height: 14, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"
  });
  trama.append(crearSvg("rect", { class: "trama-fondo", width: 14, height: 14 }),
    crearSvg("path", { class: "trama-raya", d: "M0 0V14" }));
  definiciones.append(trama);
  return definiciones;
}

function dibujarGeometria({ features, recuadro_canarias, atribucion }) {
  const [minLon, minLat, maxLon, maxLat] = recuadro_canarias;
  const puntos = features.flatMap(feature => leerAnillos(feature.geometry).flat());
  puntos.push(proyectar([minLon, minLat]), proyectar([maxLon, maxLat]));

  const svg = crearSvg("svg", {
    viewBox: calcularEncuadre(puntos, 15), role: "group", "aria-label": "Mapa de España por comunidades autónomas"
  });
  const formas = crearSvg("g");
  for (const feature of features) {
    const forma = crearForma(feature);
    mapa.formas.set(feature.properties.codigo, forma);
    formas.append(forma);
  }
  // Las capas de contornos van encima de todo: así un borde nunca queda tapado por el vecino
  svg.append(crearTrama(), ...crearRecuadroCanarias(recuadro_canarias), formas,
    ...["pocas", "seleccion", "activa"].map(capa => crearSvg("g", { id: "contorno-" + capa, class: "contorno", "aria-hidden": "true" })));
  porId("mapa-lienzo").replaceChildren(svg);
  porId("mapa-atribucion").textContent = atribucion;
}

// Copia la silueta de unas comunidades (o su círculo, si lo tienen) en una capa de contornos
function dibujarContornos(capa, codigos) {
  const siluetas = codigos.map(codigo => mapa.formas.get(codigo)).filter(Boolean)
    .map(forma => (forma.querySelector(".marcador") ?? forma.querySelector("path")).cloneNode());
  porId("contorno-" + capa)?.replaceChildren(...siluetas);
}

// ------------------------------------------------------------------
// Pintar los datos: colores, leyenda y ranking
// ------------------------------------------------------------------
function pintarMapa() {
  const { datos, sexo, anio } = mapa.respuesta;
  const escala = calcularEscala(datos, mapa.metrica);
  porId("mapa-titulo").textContent = METRICAS[mapa.metrica].nombre;
  porId("estado-mapa").textContent = sexo + " · " + anio;

  for (const fila of datos) {
    const forma = mapa.formas.get(fila.codigo);
    if (!forma) continue;
    colorear(forma, fila[mapa.metrica], escala);
    forma.setAttribute("aria-label", describirComunidad(fila));
  }
  dibujarContornos("pocas", datos.filter(fila => fila.pocas_defunciones).map(fila => fila.codigo));
  pintarLeyenda(datos, escala);
  pintarRanking(datos, escala);
  resaltarSeleccion();
  if (mapa.conTooltip) rellenarTooltip(mapa.conTooltip);
}

// Hasta cuatro marcas entre el mínimo y el máximo; las defunciones, sin decimales ni repetidas
function calcularMarcas({ minimo, maximo }) {
  const marcas = [0, 1 / 3, 2 / 3, 1].map(parte => minimo + (maximo - minimo) * parte);
  return METRICAS[mapa.metrica].esTasa ? marcas : [...new Set(marcas.map(Math.round))];
}

function crearBarraDeColor(escala) {
  if (escala.minimo === escala.maximo) {
    // Un solo valor: el de todas las comunidades o, si la escala deja fuera a algunas, el de las fiables
    const quienes = escala.excluyePocas
      ? "Comunidades con " + mapa.respuesta.umbral_defunciones + " defunciones o más: "
      : "Todas las comunidades: ";
    return crearClave("muestra-minimo", quienes + escribirValor({ [mapa.metrica]: escala.minimo }, mapa.metrica));
  }
  const barra = crear("div", "barra-color");
  for (const valor of calcularMarcas(escala)) {
    const marca = crear("span", "barra-marca-valor", escribirValor({ [mapa.metrica]: valor }, mapa.metrica));
    marca.style.setProperty("--x", situarEnEscala(valor, escala));
    barra.append(marca);
  }
  return barra;
}

function crearClave(claseMuestra, texto) {
  const clave = crear("p", "leyenda-clave");
  clave.append(crear("span", "muestra " + claseMuestra), texto);
  return clave;
}

function pintarLeyenda(datos, escala) {
  const nodos = [crear("p", "leyenda-titulo", escribirTituloConUnidad(mapa.metrica))];
  if (escala) nodos.push(crearBarraDeColor(escala));
  if (datos.some(fila => fila[mapa.metrica] === null)) nodos.push(crearClave("muestra-sin-dato", "sin dato"));
  if (datos.some(fila => fila.pocas_defunciones)) nodos.push(crearClave("muestra-pocas", escribirAvisoPocas()));
  if (escala?.excluyePocas) {
    nodos.push(crear("p", "leyenda-nota", "La escala no incluye las comunidades con pocas defunciones."));
  }
  porId("mapa-leyenda").replaceChildren(...nodos);
}

// De mayor a menor; las comunidades sin dato, al final
function ordenarFilas(datos, metrica) {
  return [...datos].sort((a, b) => (b[metrica] ?? -1) - (a[metrica] ?? -1));
}

// El largo de la barra se mide desde 0 hasta el máximo de la escala
function calcularLargoBarra(valor, { maximo }) {
  // Una comunidad con pocas defunciones puede superar el máximo: su barra se queda en el 100 %
  return maximo > 0 ? Math.min(100, Math.max(0, valor / maximo * 100)) : 0;
}

// El color de la barra es el mismo que en el mapa
function crearFilaRanking(fila, escala) {
  const valor = fila[mapa.metrica];
  const elemento = crear("li", "ranking-fila");
  elemento.dataset.codigo = fila.codigo;
  const nombre = crear("span", "ranking-nombre", fila.territorio);
  if (fila.pocas_defunciones) nombre.append("*");
  const pista = crear("span", "ranking-pista");
  if (valor !== null) {
    const barra = crear("span", "ranking-barra");
    barra.style.width = calcularLargoBarra(valor, escala) + "%";
    colorear(barra, valor, escala);
    pista.append(barra);
  }
  elemento.append(nombre, pista, crear("span", "ranking-valor", escribirValor(fila, mapa.metrica)));
  elemento.addEventListener("click", () => seleccionar(fila.codigo));
  elemento.addEventListener("pointerenter", () => resaltarActiva(fila.codigo));
  elemento.addEventListener("pointerleave", () => resaltarActiva(null));
  return elemento;
}

function pintarRanking(datos, escala) {
  porId("mapa-ranking").replaceChildren(...ordenarFilas(datos, mapa.metrica).map(fila => crearFilaRanking(fila, escala)));
  porId("ranking-unidad").textContent = escribirTituloConUnidad(mapa.metrica);
  porId("ranking-nota").textContent = datos.some(fila => fila.pocas_defunciones) ? "* " + escribirAvisoPocas() : "";
}

// ------------------------------------------------------------------
// Interacción: resaltar, seleccionar y tooltip
// ------------------------------------------------------------------
function marcarFilas(clase, codigo) {
  for (const fila of porId("mapa-ranking").children) {
    fila.classList.toggle(clase, fila.dataset.codigo === codigo);
  }
}

// Comunidad bajo el puntero o con el foco: se marca en el mapa y en el ranking
function resaltarActiva(codigo) {
  dibujarContornos("activa", codigo ? [codigo] : []);
  marcarFilas("activa", codigo);
}

function resaltarSeleccion() {
  dibujarContornos("seleccion", mapa.seleccion ? [mapa.seleccion] : []);
  marcarFilas("seleccionada", mapa.seleccion);
}

// Clic o Enter: selecciona la comunidad, o la suelta si ya lo estaba
function seleccionar(codigo) {
  mapa.seleccion = mapa.seleccion === codigo ? null : codigo;
  resaltarSeleccion();
  for (const fila of mapa.respuesta?.datos ?? []) {
    mapa.formas.get(fila.codigo)?.setAttribute("aria-label", describirComunidad(fila));
  }
}

// Las tres cifras de la comunidad con sus unidades
function rellenarTooltip(codigo) {
  const fila = mapa.respuesta.datos.find(dato => dato.codigo === codigo);
  if (!fila) return false;
  const lista = crear("dl");
  for (const [metrica, { nombre }] of Object.entries(METRICAS)) {
    lista.append(crear("dt", "", nombre), crear("dd", "", escribirValor(fila, metrica)));
  }
  const nodos = [
    crear("p", "tooltip-titulo", fila.territorio + " · " + mapa.respuesta.anio), lista,
    crear("p", "tooltip-unidad", "Tasas: " + mapa.respuesta.unidad)
  ];
  if (fila.pocas_defunciones) nodos.push(crear("p", "tooltip-aviso", escribirAvisoPocas()));
  porId("mapa-tooltip").replaceChildren(...nodos);
  return true;
}

// Coloca el tooltip junto a un punto de la pantalla sin que se salga del mapa
function colocarTooltip(x, y) {
  const tooltip = porId("mapa-tooltip");
  const marco = tooltip.parentElement.getBoundingClientRect();
  const { offsetWidth: ancho, offsetHeight: alto } = tooltip;
  const limitar = (valor, maximo) => Math.max(0, Math.min(valor, maximo));
  const cabeDerecha = x - marco.left + 16 + ancho <= marco.width;
  const cabeAbajo = y - marco.top + 16 + alto <= marco.height;
  tooltip.style.left = limitar(x - marco.left + (cabeDerecha ? 16 : -ancho - 16), marco.width - ancho) + "px";
  tooltip.style.top = limitar(y - marco.top + (cabeAbajo ? 16 : -alto - 16), marco.height - alto) + "px";
}

function mostrarTooltip(codigo, x, y) {
  if (!mapa.respuesta || !rellenarTooltip(codigo)) return;
  mapa.conTooltip = codigo;
  porId("mapa-tooltip").hidden = false;
  colocarTooltip(x, y);
  resaltarActiva(codigo);
}

function ocultarTooltip() {
  mapa.conTooltip = null;
  porId("mapa-tooltip").hidden = true;
  resaltarActiva(null);
}

// Ratón, dedo y teclado sobre una comunidad
function conectarForma(forma, codigo) {
  const seguirPuntero = evento => mostrarTooltip(codigo, evento.clientX, evento.clientY);
  forma.addEventListener("pointerenter", seguirPuntero);
  forma.addEventListener("pointermove", seguirPuntero);
  // Con el dedo, el tooltip se queda hasta tocar otro sitio (lo cierra «blur»)
  forma.addEventListener("pointerleave", evento => { if (evento.pointerType === "mouse") ocultarTooltip(); });
  forma.addEventListener("focus", () => {
    if (mapa.conTooltip === codigo) return;   // el puntero ya lo ha colocado
    const caja = forma.getBoundingClientRect();
    mostrarTooltip(codigo, caja.left + caja.width / 2, caja.top + caja.height / 2);
  });
  forma.addEventListener("blur", ocultarTooltip);
  forma.addEventListener("click", () => seleccionar(codigo));
  forma.addEventListener("keydown", evento => {
    if (evento.key === "Enter" || evento.key === " ") {
      evento.preventDefault();
      seleccionar(codigo);
    } else if (evento.key === "Escape") {
      ocultarTooltip();
    }
  });
}

// ------------------------------------------------------------------
// Carga
// ------------------------------------------------------------------

// Borra el dibujo y muestra un mensaje. Al volver a cargar saldrán otra vez los esqueletos
function sustituirMapaPorAviso(mensaje, reintentar) {
  ocultarTooltip();
  mapa.respuesta = null;
  mapa.formas.clear();
  for (const id of ["mapa-lienzo", "mapa-ranking", "mapa-leyenda"]) porId(id).replaceChildren();
  for (const id of ["estado-mapa", "mapa-atribucion", "ranking-unidad", "ranking-nota"]) porId(id).textContent = "";
  porId("mapa-cuerpo").hidden = true;
  mostrarAviso(porId("aviso-mapa"), mensaje, reintentar);
}

async function cargarMapa() {
  const idPeticion = ++mapa.ultimaPeticion;
  const cuerpo = porId("mapa-cuerpo");
  porId("aviso-mapa").hidden = true;
  cuerpo.hidden = false;
  cuerpo.classList.add("cargando");
  cuerpo.setAttribute("aria-busy", "true");

  try {
    // pedir() guarda las respuestas, así que la geometría se descarga una sola vez
    const [geometria, respuesta] = await Promise.all([
      pedir("data/comunidades.geojson"),
      pedir("/mapa", { causa: estado.causa, sexo: estado.sexo, anio: anioDelMapa() })
    ]);
    if (idPeticion !== mapa.ultimaPeticion) return;
    if (!respuesta.datos.length) {
      sustituirMapaPorAviso(respuesta.mensaje);
    } else {
      mapa.respuesta = respuesta;
      if (!mapa.formas.size) dibujarGeometria(geometria);
      pintarMapa();
    }
  } catch (error) {
    if (idPeticion !== mapa.ultimaPeticion) return;
    console.error(error);
    sustituirMapaPorAviso("No se pudo mostrar el mapa. " + error.message, cargarMapa);
  }
  cuerpo.classList.remove("cargando");
  cuerpo.setAttribute("aria-busy", "false");
}

function prepararMapa() {
  Object.assign(porId("anio-mapa"), { min: ANIO_MIN, max: ANIO_MAX });
  porId("anio-mapa").addEventListener("input", evento => {
    cambiarFiltros({ anioMapa: normalizarAnioMapa(Number(evento.target.value), estado.hasta) }, 250);
  });
  document.querySelectorAll('input[name="metrica"]').forEach(opcion => {
    opcion.checked = opcion.value === mapa.metrica;   // el navegador puede recordar otra al recargar
    opcion.addEventListener("change", () => {
      mapa.metrica = opcion.value;
      pintarControlesMapa();
      if (mapa.respuesta) pintarMapa();   // no hace falta pedir nada: la respuesta trae las tres
    });
  });
}
