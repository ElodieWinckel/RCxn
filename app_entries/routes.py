from . import app_entries_blueprint
import re
from flask import render_template, Response, url_for
from rdflib import Graph, URIRef, Literal, Namespace, RDF, RDFS, FOAF, SKOS, DCTERMS
from collections import defaultdict
import ttl3d

# Load the graphs and namespaces defined in graph_loader.py
from graph_loader import (g, ont, casa, cx, compcon, evid, frac, gest, lg, links, membr, olia, oliatop, rcxn, rsrch)

###################################################
### FUNCTIONS
###################################################

def get_macrolanguage(lang_uri, graph, is_variety_of):
    """
    Walks up the isVarietyOf chain until it finds
    the top-level 'macrolanguage' (no parent).
    """
    current = lang_uri
    visited = set()  # to avoid infinite loops if bad data
    while True:
        parents = list(graph.objects(subject=current, predicate=is_variety_of))
        if not parents:
            # no further parent, return current as the macrolanguage
            return current
        parent = parents[0]
        if parent in visited:
            # cycle detected
            return current
        visited.add(parent)
        current = parent

# A list of prefixes that we might want to delete later from the URI
prefixes = ("http://example.org/cx/|"
            "http://example.org/rd/|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/Abox/membr#|"
            "http://purl.org/olia/olia.owl#|"
            "http://purl.org/olia/olia-top.owl#|"
            "http://www.w3.org/2000/01/rdf-schema#|"
            "http://www.w3.org/1999/02/22-rdf-syntax-ns#|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/gest#|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/evid#|"
            "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/compcon#|"
            "http://purl.org/dc/terms/")

def get_label_or_iri(term, data_graph, ont_graph):
    """Return skos:prefLabel or rdfs:label from ontologies if available."""
    if isinstance(term, Literal):
        return str(term)
    elif isinstance(term, URIRef):
        # First try ontology graph with preflabel
        for label in ont_graph.objects(term, SKOS.prefLabel):
            return str(label)
        # Then try ontology graph with label
        for label in ont_graph.objects(term, RDFS.label):
            return str(label)
        # Fallback: maybe the data graph has labels too
        for label in data_graph.objects(term, RDFS.label):
            return str(label)
        # Last resort: strip prefixes
        return re.sub(prefixes, "", str(term))
    else:
        return str(term)

def get_definition(term, data_graph, ont_graph):
    """Return rdfs:comment from ontologies if available."""
    if isinstance(term, Literal):
        return str("")
    elif isinstance(term, URIRef):
        # Keep only the text, getting rid of html code <a>, </i> etc.
        for definition in ont_graph.objects(term, RDFS.comment):
            return re.sub(r'<[^>]+>', '', str(definition))
        # Fallback: maybe the data graph has labels too
        for definition in data_graph.objects(term, RDFS.comment):
            return re.sub(r'<[^>]+>', '', str(definition))
        # Last resort: empty string
        return str("")
    else:
        return str("")

def identify_construction_element_triples(slots_uri):
    # Step 1: Extract the elements of the sequence
    unique_slot_uri = []
    for predicate, obj in g.predicate_objects(subject=slots_uri):
        if predicate.startswith(str(RDF)) and predicate[len(str(RDF))] == "_":  # Check for rdf:_n
            unique_slot_uri.append(obj)
    # Step 2: Identify the sequence members that have slots
    list_of_nested = []
    for slot_uri in unique_slot_uri:
        for predicate, obj in g.predicate_objects(subject=slot_uri):
            if str(predicate) == "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#hasSlots":
                list_of_nested.append(str(slot_uri))
    # Step 3: Collect triples where each sequence member is the subject
    elements = []
    colloprofiles = []
    for slot_uri in unique_slot_uri:
        # Define the name of the slot
        element_number = "Element " + slot_uri[-1]
        # Extract colloprofiles for this slot
        collo = []
        for collo_list in g.objects(subject=slot_uri, predicate=evid.colloprofile):
            for item in g.items(collo_list):
                filler = g.value(item, evid.filler)
                freq = g.value(item, frac.frequency)
                freq_value = g.value(freq, RDF.value)
                collo.append({"filler": str(filler), "frequency": int(freq_value)})
        if collo:  # append only if there is a colloprofile
            collo.sort(key=lambda x: x["frequency"], reverse=True)  # Sort by frequency (descending)
            colloprofiles.append({
                "subject_name": element_number,
                "collocations": collo
            })
        # Gather triplets
        for predicate, obj in g.predicate_objects(subject=slot_uri):
            if str(predicate) == "http://www.w3.org/1999/02/22-rdf-syntax-ns#type":  # special case for type obligatory/optional slot
                elements.append({
                    'subject': element_number,
                    'property': "Optionality",
                    'definition': get_definition(obj, g, ont),
                    'object': get_label_or_iri(obj, g, ont),
                })
            elif predicate == evid.colloprofile:  # special case for colloprofile
                elements.append({
                    'subject': element_number,
                    'property': "Colloprofile",
                    'object': "See colloprofile for " + element_number + " below",
                })
            elif predicate == rcxn.hasSlotForm and not isinstance(obj, Literal): # the value of hasSlotForm should only be kept if it is a literal object (this is specific for CASA entries)
                pass
            elif str(predicate).startswith(
                    "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/compcon#"):  # deal with comparative concepts
                compcon_uri = obj.replace("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/compcon#","")
                compcon_type_abbreviation = compcon_uri[:3]
                elements.append({
                    'subject': element_number,
                    'property': get_label_or_iri(predicate, g, ont) + " (" + compcon_type_abbreviation + ")",
                    'definition': get_definition(obj, g, ont),
                    'object': get_label_or_iri(obj, g, ont),
                    'href_compcon': compcon_uri,
                })
            else:  # all other cases
                elements.append({
                    'subject': element_number,
                    'property': get_label_or_iri(predicate, g, ont),
                    'definition': get_definition(obj, g, ont),
                    'object': get_label_or_iri(obj, g, ont),
                })

        # Step 4: Collect triples for form of each sequence member
        subject_slotform = URIRef(str(slot_uri) + "_Form")
        for predicate, obj in g.predicate_objects(subject=subject_slotform):
            if str(predicate) == "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#hasSyntacticForm" or str(predicate) == "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#hasStem":  # special case for values that should be displayed as a link
                title = g.value(obj, rcxn.hasTitle)
                elements.append({
                    'subject': element_number,
                    'property': get_label_or_iri(predicate, g, ont),
                    'object': get_label_or_iri(title, g, ont),
                    'definition': get_definition(obj, g, ont),
                    'href': get_label_or_iri(obj, g, ont),
                })
            else:
                elements.append({
                    'subject': element_number,
                    'property': get_label_or_iri(predicate, g, ont),
                    'definition': get_definition(obj, g, ont),
                    'object': get_label_or_iri(obj, g, ont),
                })

        # Step 5: Collect triples for index of each sequence member
        subject_index = URIRef(str(slot_uri) + "_Index")
        for predicate, obj in g.predicate_objects(subject=subject_index):
            elements.append({
                'subject': element_number,
                'property': get_label_or_iri(predicate, g, ont),
                'definition': get_definition(obj, g, ont),
                'object': get_label_or_iri(obj, g, ont),
            })
    elements[:] = [item for item in elements if item['property'] != "type"]
    elements[:] = [item for item in elements if item['property'] != "hasIndex"]
    return elements, colloprofiles, list_of_nested

def identify_phase_triples(slots_uri):
    # Step 1: Extract the elements of the sequence
    unique_slot_uri = []
    for predicate, obj in g.predicate_objects(subject=slots_uri):
        if predicate.startswith(str(RDF)) and predicate[len(str(RDF))] == "_":
            unique_slot_uri.append(obj)

    # Step 2: Collect triples
    elements = []

    for slot_uri in unique_slot_uri:
        phase_number = "Phase " + slot_uri[-1]

        for predicate, obj in g.predicate_objects(subject=slot_uri):
            elements.append({
                "phase": phase_number,
                "property": get_label_or_iri(predicate, g, ont),
                "definition": get_definition(obj, g, ont),
                "object": get_label_or_iri(obj, g, ont),
            })
    elements[:] = [item for item in elements if item['property'] != "type"]

    # Step 3: Pivot the table
    table = defaultdict(lambda: defaultdict(list))

    for row in elements:
        table[row["property"]][row["phase"]].append(row["object"])

    # Convert to ordinary dicts
    table = {
        prop: dict(phases)
        for prop, phases in table.items()
    }

    # Keep phases in order
    phase_names = sorted(
        {row["phase"] for row in elements},
        key=lambda p: int(p.split()[1])
    )

    return phase_names, table

def find_compcon_uri_by_label(label_compcon) -> str:
    uri_compcon = ont.value(predicate=RDFS.label, object=Literal(label_compcon))
    if uri_compcon is None:
        uri_compcon = ont.value(predicate=SKOS.altLabel, object=Literal(label_compcon))
    uri_compcon_no_prefix = re.sub(prefixes, "", str(uri_compcon))
    return uri_compcon_no_prefix

###################################################
### CREATE A LIST OF CONSTRUCTIONS (BY DEFAULT: ORGANIZED BY LANGUAGE)
###################################################

@app_entries_blueprint.route("/")
def list_view():
    constructions = []

    # SPARQL queries to get the title for each construction
    query_nongesture = """
    PREFIX rcxn: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#>
    PREFIX lg: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#>
    SELECT ?construction ?title ?language
    WHERE {
        ?construction a rcxn:Construction .
        ?construction rcxn:hasTitle ?title .
        ?construction lg:partOfLanguage ?language .
    }
    """

    query_gesture = """
        PREFIX rcxn: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#>
        PREFIX lg: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#>
        SELECT ?construction ?title ?language
        WHERE {
            ?construction a gest:GestureConstruction .
            ?construction rcxn:hasTitle ?title .
            ?construction lg:partOfLanguage ?language .
        }
        """

    # Execute the SPARQL queries
    results_nongesture = g.query(query_nongesture)
    results_gesture = g.query(query_gesture)

    # Prepare list of constructions to pass to html
    for row in results_nongesture:
        construction_uri = str(row.construction)
        title = str(row.title)
        variety_uri = row.language
        variety = str(next(ont.objects(subject=variety_uri, predicate=RDFS.label), ""))
        macrolanguage_uri = get_macrolanguage(variety_uri, ont, lg.isVarietyOf)
        macrolanguage_label = str(next(ont.objects(subject=macrolanguage_uri, predicate=RDFS.label), ""))

        # Append construction details as dictionary
        constructions.append({
            'uri': construction_uri,
            'title': title,
            'variety': variety,
            'macrolanguage': macrolanguage_label,
            'type': "nongesture"
        })
    for row in results_gesture:
        construction_uri = str(row.construction)
        title = str(row.title)
        variety_uri = row.language
        variety = str(next(ont.objects(subject=variety_uri, predicate=RDFS.label), ""))
        macrolanguage_uri = get_macrolanguage(variety_uri, ont, lg.isVarietyOf)
        macrolanguage_label = str(next(ont.objects(subject=macrolanguage_uri, predicate=RDFS.label), ""))

        # Append construction details as dictionary
        constructions.append({
            'uri': construction_uri,
            'title': title,
            'variety': variety,
            'macrolanguage': macrolanguage_label,
            'type': "gesture"
        })

    # Sorting in alphabetical order
    constructions = sorted(
        constructions,
        key=lambda x: (x['macrolanguage'].lower(), x['title'].lower())
    )

    return render_template("app_entries/list.html", constructions=constructions)

########################################################
### CREATE A LIST OF CONSTRUCTIONS FOR ONE PROJECT ONLY
########################################################
# TODO: for the moment, that's for project 10 (Elizaveta), best would be to filter by project on demand

@app_entries_blueprint.route("/project/Petrenko")
def project_list_view():
    constructions = []

    # SPARQL queries to get the title for each construction
    query_nongesture = """
    PREFIX rcxn: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#>
    PREFIX lg: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#>
    SELECT ?construction ?title ?language
    WHERE {
        ?construction a rcxn:Construction .
        ?construction rcxn:hasTitle ?title .
        ?construction lg:partOfLanguage ?language .
        ?construction rcxn:hasMetadata ?meta .
        ?meta rcxn:annotator membr:Petrenko .
    }
    """

    query_gesture = """
        PREFIX rcxn: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#>
        PREFIX lg: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#>
        SELECT ?construction ?title ?language
        WHERE {
            ?construction a gest:GestureConstruction .
            ?construction rcxn:hasTitle ?title .
            ?construction lg:partOfLanguage ?language .
            ?construction rcxn:hasMetadata ?meta .
            ?meta rcxn:annotator membr:Petrenko .
        }
        """

    # Execute the SPARQL queries
    results_nongesture = g.query(query_nongesture)
    results_gesture = g.query(query_gesture)

    # Prepare list of constructions to pass to html
    for row in results_nongesture:
        construction_uri = str(row.construction)
        title = str(row.title)
        variety_uri = row.language
        variety = str(next(ont.objects(subject=variety_uri, predicate=RDFS.label), ""))
        macrolanguage_uri = get_macrolanguage(variety_uri, ont, lg.isVarietyOf)
        macrolanguage_label = str(next(ont.objects(subject=macrolanguage_uri, predicate=RDFS.label), ""))

        # Append construction details as dictionary
        constructions.append({
            'uri': construction_uri,
            'title': title,
            'variety': variety,
            'macrolanguage': macrolanguage_label,
            'type': "nongesture"
        })
    for row in results_gesture:
        construction_uri = str(row.construction)
        title = str(row.title)
        variety_uri = row.language
        variety = str(next(ont.objects(subject=variety_uri, predicate=RDFS.label), ""))
        macrolanguage_uri = get_macrolanguage(variety_uri, ont, lg.isVarietyOf)
        macrolanguage_label = str(next(ont.objects(subject=macrolanguage_uri, predicate=RDFS.label), ""))

        # Append construction details as dictionary
        constructions.append({
            'uri': construction_uri,
            'title': title,
            'variety': variety,
            'macrolanguage': macrolanguage_label,
            'type': "gesture"
        })

    # Sorting in alphabetical order
    constructions = sorted(
        constructions,
        key=lambda x: (x['macrolanguage'].lower(), x['title'].lower())
    )

    return render_template("app_entries/list.html", constructions=constructions)

###################################################
### CREATE A CUSTOM LIST OF CONSTRUCTIONS
###################################################

@app_entries_blueprint.route("/query/")
# TODO: Eventually, this page could be a query page where visitors can enter they research criteria (look for a specific research question, a specific annotator, etc.)
# Since I'm not sure yet how to best do it (and what filter would make sense beyond research question and annotator), the current implementation is displaying a simple list organized by contributor/annotator.
# NB: First, it was organized by research question, but the result was messy. The current display seems to be the best one.
def custom_list_view():
    constructions = []

    # SPARQL queries to get the title for each construction
    query_nongesture = """
    PREFIX rcxn: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#>
    PREFIX lg: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#>
    SELECT ?construction ?title ?language ?rq ?annotator
    WHERE {
        ?construction a rcxn:Construction .
        ?construction rcxn:hasTitle ?title .
        ?construction lg:partOfLanguage ?language .
        ?construction rcxn:hasMetadata ?meta .
        ?meta rcxn:annotator ?annotator .
        ?finding rsrch:basedOn ?construction .
        ?rq rsrch:hasFindings ?finding .
    }
    """

    query_gesture = """
        PREFIX rcxn: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#>
        PREFIX lg: <https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#>
        SELECT ?construction ?title ?language ?rq ?annotator
        WHERE {
            ?construction a gest:GestureConstruction .
            ?construction rcxn:hasTitle ?title .
            ?construction lg:partOfLanguage ?language .
            ?construction rcxn:hasMetadata ?meta .
            ?meta rcxn:annotator ?annotator .
            ?finding rsrch:basedOn ?construction .
            ?rq rsrch:hasFindings ?finding .
        }
        """

    # Execute the SPARQL queries
    results_nongesture = g.query(query_nongesture)
    results_gesture = g.query(query_gesture)

    # Prepare list of constructions to pass to html
    for row in results_nongesture:
        construction_uri = str(row.construction)
        title = str(row.title)
        variety_uri = row.language
        rq = str(g.value(row.rq, rsrch.projectName))
        annotator_familyname = str(g.value(row.annotator, FOAF.familyName))
        annotator_givenname = str(g.value(row.annotator, FOAF.givenName))
        variety = str(next(ont.objects(subject=variety_uri, predicate=RDFS.label), ""))
        macrolanguage_uri = get_macrolanguage(variety_uri, ont, lg.isVarietyOf)
        macrolanguage_label = str(next(ont.objects(subject=macrolanguage_uri, predicate=RDFS.label), ""))

        # Append construction details as dictionary
        constructions.append({
            'uri': construction_uri,
            'title': title,
            'variety': variety,
            'macrolanguage': macrolanguage_label,
            'type': "nongesture",
            'rq': rq,
            'annotator_familyname': annotator_familyname,
            'annotator_givenname': annotator_givenname,
        })

    for row in results_gesture:
        construction_uri = str(row.construction)
        title = str(row.title)
        variety_uri = row.language
        rq = str(g.value(row.rq, rsrch.projectName))
        annotator_familyname = str(g.value(row.annotator, FOAF.familyName))
        annotator_givenname = str(g.value(row.annotator, FOAF.givenName))
        variety = str(next(ont.objects(subject=variety_uri, predicate=RDFS.label), ""))
        macrolanguage_uri = get_macrolanguage(variety_uri, ont, lg.isVarietyOf)
        macrolanguage_label = str(next(ont.objects(subject=macrolanguage_uri, predicate=RDFS.label), ""))

        # Append construction details as dictionary
        constructions.append({
            'uri': construction_uri,
            'title': title,
            'variety': variety,
            'macrolanguage': macrolanguage_label,
            'type': "gesture",
            'rq': rq,
            'annotator_familyname': annotator_familyname,
            'annotator_givenname': annotator_givenname,
        })

    # Sorting in alphabetical order
    constructions = sorted(
        constructions,
        key=lambda x: (x['rq'].lower(), x['title'].lower())
    )

    return render_template("app_entries/query.html", constructions=constructions)

###################################################
### CREATE CONSTRUCTION ENTRIES
###################################################

@app_entries_blueprint.route('/construction/<path:uri>', endpoint='construction_detail')
def construction_detail(uri):

    # Rebuild the full URI for the construction
    entry_uri = URIRef("http://example.org/cx/" + uri)
    # Rebuilt the full URI for the meaning of the construction
    meaning_uri = URIRef("http://example.org/cx/" + uri + "_Meaning")
    # Rebuilt the full URI for the sequence of elements / slots
    slots_uri = URIRef("http://example.org/cx/" + uri + "_slots")
    # Rebuilt the full URI for metadata
    metadata_uri = URIRef("http://example.org/cx/" + uri + "_MD")

    # Collect all triples where entry_uri is the subject
    triples = []
    links = []
    for predicate, obj in g.predicate_objects(subject=entry_uri):
        if str(predicate) == str(RDF.type):  # RDF.type is not interesting to display
            pass
        elif str(predicate).startswith(
                "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#"):  # deal with links
            name_of_link = get_label_or_iri(predicate, g, ont)
            object_value = get_label_or_iri(obj, g, ont)
            uri = URIRef(f"http://example.org/cx/{object_value}")
            for title in g.objects(subject=uri, predicate=rcxn.hasTitle):
                lang_uri = g.value(subject=uri, predicate=lg.partOfLanguage)
                links.append({
                    'property': name_of_link,
                    'object': get_label_or_iri(title, g, ont),
                    'href': object_value,
                    'lang': get_label_or_iri(lang_uri, g, ont),
                })
        elif str(predicate).endswith(
                "elementOf"):  # Links: Special case for "element of", which is not part of the ontology of links
            name_of_link = get_label_or_iri(predicate, g, ont)
            object_value = get_label_or_iri(obj, g, ont)
            uri = URIRef(f"http://example.org/cx/{object_value}")
            for title in g.objects(subject=uri, predicate=rcxn.hasTitle):
                lang_uri = g.value(subject=uri, predicate=lg.partOfLanguage)
                links.append({
                    'property': name_of_link,
                    'object': get_label_or_iri(title, g, ont),
                    'href': object_value,
                    'lang': get_label_or_iri(lang_uri, g, ont),
                })
        elif str(predicate).startswith(
                "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/compcon#"):  # deal with comparative concepts
            compcon_label = get_label_or_iri(obj, g, ont)
            compcon_uri = find_compcon_uri_by_label(compcon_label)
            compcon_type_abbreviation = compcon_uri[:3]
            triples.append({
                'property': get_label_or_iri(predicate, g, ont) + " (" + compcon_type_abbreviation + ")",
                'object': get_label_or_iri(obj, g, ont),
                'url': compcon_uri,
                'definition': get_definition(obj, g, ont),
            })
        else:  # all other triples with entry_uri as subject go into the list triples (displayed below the title)
            triples.append({
                'property': get_label_or_iri(predicate, g, ont),
                'object': get_label_or_iri(obj, g, ont),
                'definition': get_definition(obj, g, ont),
            })

    # Add triples for meaning
    for predicate, obj in g.predicate_objects(subject=meaning_uri):
        if str(predicate) == "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#hasMeaning":
            meaning_text = re.sub(prefixes, "", str(obj))
            html_code = re.sub(r'\[([^\]]*)\](\d+)', r'<ce\2>\1</ce\2>', meaning_text)
            triples.append({
                'property': "Meaning of the construction",
                'object': html_code,
            })
        else:
            if str(predicate) != "http://www.w3.org/1999/02/22-rdf-syntax-ns#type":
                triples.append({
                    'property': get_label_or_iri(predicate, g, ont),
                    'object': get_label_or_iri(obj, g, ont),
                    'definition': get_definition(obj, g, ont),
                })

    triples[:] = [item for item in triples if item['property'] != "hasConstructionMeaning"]
    triples[:] = [item for item in triples if item['property'] != "hasSlots"]
    triples[:] = [item for item in triples if item['property'] != "hasExample"]
    triples[:] = [item for item in triples if item['property'] != "hasMetadata"]
    triples[:] = [item for item in triples if item['property'] != "Title"]
    triples[:] = [item for item in triples if item['property'] != "based on"]
    triples[:] = [item for item in triples if item['property'] != "has gesture"]

    # Sort the list triples
    def custom_sort_key_for_triples(triple):
        property_value = triple["property"]  # Access the "property" key
        # Define the custom order
        custom_order_for_triples = {"Part of language": 0,
                                    "comment": 2,
                                    "Comparative Concept (cxn)": 3,
                                    "Comparative Concept (sem)": 4,
                                    "Comparative Concept (inf)": 5,
                                    "Comparative Concept (str)": 6}
        # Return the custom order if the property is in the list
        return custom_order_for_triples.get(property_value, 1)
    triples = sorted(triples, key=custom_sort_key_for_triples)

    # Group the list triple by property
    grouped_triples = defaultdict(list)
    for triple in triples:
        grouped_triples[triple['property']].append(triple)

    # Collect triples for elements / slots
    elements, colloprofiles, list_of_nested = identify_construction_element_triples(slots_uri)
    for nested in list_of_nested:
        slot_uri_nested = URIRef(nested + "_slots")
        nested_elements, nested_colloprofiles, nested_list_of_nested = identify_construction_element_triples(slot_uri_nested)
        # Define the name of the slot
        element_number = "Element " + nested[-1]
        elements.append({
            'subject': str(element_number),
            'children': nested_elements
        })
        colloprofiles = colloprofiles + nested_colloprofiles

    # Collect gesture constructions used
    gesture_title = []
    for gesture_usage_uri in g.objects(subject=entry_uri, predicate=gest.hasGesture):
        gesture_uri = g.value(subject=gesture_usage_uri, predicate=gest.uses)
        # Identify the start of the gesture
        start_of_gesture_iri = g.value(subject=gesture_usage_uri, predicate=gest.starts)
        start_of_gesture_number = start_of_gesture_iri.split("_")[-1]
        # Identify end of the gesture
        end_of_gesture_iri = g.value(subject=gesture_usage_uri, predicate=gest.ends)
        end_of_gesture_number = end_of_gesture_iri.split("_")[-1]
        for obj in g.objects(subject=gesture_uri, predicate=rcxn.hasTitle):
            gesture_title.append({
                'title': str(obj),
                'uri': re.sub(prefixes, "", str(gesture_uri)),
                'start_element': "Element " + start_of_gesture_number,
                'end_element': "Element " + end_of_gesture_number
            })

    triples[:] = [item for item in triples if item['property'] != "has gesture"]

    # Collect triples for examples
    # Step 1: Extract the examples
    examples_uri = []
    for predicate, obj in g.predicate_objects(subject=entry_uri):
        if predicate.endswith("hasExample"):
            examples_uri.append(obj)
    # Step 2: Collect triples associated with example
    examples = []
    for example in examples_uri:
        for predicate, obj in g.predicate_objects(subject=example):
            if str(predicate) == "http://example.org/cx/hasAnnotatedText":
                example_text = re.sub(prefixes, "", str(obj))
                html_code = re.sub(r'\[([^\]]*)\](\d+)', r'<ce\2>\1</ce\2>', example_text)
                examples.append({
                    'subject': re.sub(prefixes, "", str(example)),
                    'property': "Text",
                    'object': html_code,
                })
            else:
                examples.append({
                    'subject': re.sub(prefixes, "", str(example)),
                    'property': re.sub(prefixes, "", str(predicate)),
                    'object': re.sub(prefixes, "", str(obj)),
                })
    examples[:] = [item for item in examples if item['property'] != "type"]
    examples[:] = [item for item in examples if item['property'] != "hasText"]
    # Step 3: Sort the properties to have the text first
    examples = sorted(examples, key=lambda x: {key: index for index, key in enumerate(['Text', 'hasTransliteration', 'hasGlosses', 'hasTranslation', 'comment'])}.get(x['property'], 5))
    # Step 3: Group by example
    grouped_examples = {}
    for item in examples:
        subject = item['subject']
        if subject not in grouped_examples:
            grouped_examples[subject] = []
        grouped_examples[subject].append({'property': item['property'], 'object': item['object']})

    # Collect triples for metadata
    metadata = []
    for predicate, obj in g.predicate_objects(subject=metadata_uri):
        if str(predicate) == "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#annotator":
            given = g.value(subject=obj, predicate=FOAF.givenName)
            family = g.value(subject=obj, predicate=FOAF.familyName)
            homepage = g.value(subject=obj, predicate=FOAF.homepage)
            metadata.append({
                'property': get_label_or_iri(predicate, g, ont),
                'given': get_label_or_iri(given, g, ont),
                'family': get_label_or_iri(family, g, ont),
                'homepage': get_label_or_iri(homepage, g, ont),
            })
        elif str(predicate) != "http://www.w3.org/1999/02/22-rdf-syntax-ns#type":
            metadata.append({
                'property': get_label_or_iri(predicate, g, ont),
                'object': get_label_or_iri(obj, g, ont),
            })
    metadata[:] = [item for item in metadata if item['property'] != "References"] # resources are delt with separately (see below "collect references")

    # collect references
    references = []
    for collection in g.objects(subject=metadata_uri, predicate=DCTERMS.references):
        for ref in g.objects(collection, DCTERMS.hasPart):
            biblio = get_label_or_iri(g.value(ref, evid.biblio), g, ont)
            references.append(biblio)
        for url in g.objects(collection, RDFS.seeAlso):
            metadata.append({
                'property': "Similar construction in other Constructicons",
                'url': get_label_or_iri(url, g, ont),
            })

    # Collect triples for research question and findings
    research = []
    for finding in g.subjects(RDF.type, rsrch.Finding):
        # Check for the triples with form (X, rsrch:basedOn, entry_uri)
        if (finding, rsrch.basedOn, entry_uri) in g:
            finding_label = g.value(finding, RDFS.label)
            for project in g.subjects(rsrch.hasFindings, finding):
                project_uri = project
                project_name = g.value(project_uri, rsrch.projectName)
                research.append({
                    'RQ': str(project_name),
                    'Findings': str(finding_label)
                })

    # Collect triples for research data
    research_data = []
    for study in g.objects(entry_uri, evid.basedOnStudy):
        type = g.value(study, RDF.type)
        repository = g.value(study, evid.repository)
        publication_iri = g.value(study, evid.publishedIn)
        publication = g.value(publication_iri, evid.biblio)
        research_data.append({'type': get_label_or_iri(type, g, ont),
                              'repository': get_label_or_iri(repository, g, ont),
                              'publication': get_label_or_iri(publication, g, ont)})

    # Fetch the title to display
    title = g.value(entry_uri, rcxn.hasTitle)

    # Create a subgraph for the visualization of links between constructions (ttl3d)
    # TODO: This does not yet includes gesture constructions
    subgraph = Graph()

    # Add the current entry and its direct links
    # First, add all triples where entry_uri is the subject
    for predicate, obj in g.predicate_objects(subject=entry_uri):
        # Add type to the subgraph
        if str(predicate) == str(RDF.type):
            subgraph.add((entry_uri, predicate, obj))
        # And add the title of the construction (we pretend it's a label)
        if str(predicate) == str(rcxn.hasTitle):
            subgraph.add((entry_uri, RDFS.label, obj))
        # And add triplets for links
        if str(predicate).startswith("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#"):
            subgraph.add((entry_uri, predicate, obj))

            # Add all triples for the object entry
            for pred, obj2 in g.predicate_objects(subject=obj):
                # Add type to the subgraph
                if str(pred) == str(RDF.type):
                    subgraph.add((obj, pred, obj2))
                # And add the title of the construction (we pretend it's a label)
                if str(pred) == str(rcxn.hasTitle):
                    subgraph.add((obj, RDFS.label, obj2))
                # And add triplets for links
                if str(pred).startswith("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#"):
                    subgraph.add((obj, pred, obj2))

                    # Add all triples for the second object entry
                    for pred2, obj3 in g.predicate_objects(subject=obj2):
                        # Add type to the subgraph
                        if str(pred2) == str(RDF.type):
                            subgraph.add((obj2, pred2, obj3))
                        # And add the title of the construction (we pretend it's a label)
                        if str(pred2) == str(rcxn.hasTitle):
                            subgraph.add((obj2, RDFS.label, obj3))
                        # And add triplets for links
                        if str(pred2).startswith("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#"):
                            subgraph.add((obj2, pred2, obj3))
                            subgraph.add((obj3, RDF.type, rcxn.Construction))
                            title_obj3 = g.value(obj3, rcxn.hasTitle)
                            subgraph.add((obj3, RDFS.label, title_obj3))

    # Add the constructions that are an element of this one
    for element in g.subjects(predicate=URIRef("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#elementOf"), object=entry_uri):
        subgraph.add((element, URIRef("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/links-1.1#elementOf"), entry_uri))
        subgraph.add((element, RDF.type, rcxn.Construction))
        title_element = g.value(element, rcxn.hasTitle)
        subgraph.add((element, RDFS.label, title_element))

    # Generate a temporary HTML file for the graph
    try:
        # Try to use ttl3d if available
        html_content = ttl3d.to_html(subgraph,
                                     view="2d",
                                     color_by="namespace",
                                     layout="force")
        # Create the filename
        graph_name = uri.replace("http://example.org/cx/", "")
        temp_html_path = f"app_entries/templates/temp_graphs/graph_{graph_name}.html"
        # Save the HTML content to a temporary file
        with open(temp_html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        # Create a URL for the temporary file
        graph_url = url_for(
            'app_entries.graph_viz',
            uri=f'temp_graphs/graph_{graph_name}.html'
        )

    except Exception as e:
        # Fallback: create a simple placeholder
        html_content = f"""
            <div style="border: 1px solid #ccc; padding: 10px; margin: 10px; text-align: center;">
                <p>Graph visualization would appear here</p>
                <p>Subgraph contains: <strong>{len(subgraph)} triples</strong></p>
            </div>
            """
        # Create a filename
        graph_name = uri.replace("http://example.org/cx/", "")
        temp_html_path = f"app_entries/templates/temp_graphs/graph_{graph_name}.html"
        # Save the placeholder to a temporary file
        with open(temp_html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        # Create a URL for the temporary file
        graph_url = url_for(
            'app_entries.graph_viz',
            uri=f'temp_graphs/graph_{graph_name}.html'
        )

    return render_template("app_entries/construction.html",
                           title=title,
                           description=grouped_triples.items(),
                           elements=elements,
                           grouped_examples=grouped_examples,
                           links=links,
                           metadata=metadata,
                           research=research,
                           research_data=research_data,
                           references=references,
                           colloprofiles=colloprofiles,
                           gesture_title=gesture_title,
                           graph_url=graph_url)

###################################################
### PATH FOR NETWORK VISUALIZATION
###################################################

# This html path is called by construction.html

@app_entries_blueprint.route("/graph/<path:uri>", endpoint='graph_viz')
def graph_viz(uri):
    return render_template(uri)

###################################################
### CREATE GESTURE CONSTRUCTION ENTRIES
###################################################

@app_entries_blueprint.route('/gest_construction/<path:uri>', endpoint='gesture_construction_detail')
def gesture_construction_detail(uri):

    # Rebuild the full URI for the construction
    gesture_uri = URIRef("http://example.org/cx/" + uri)
    # Rebuild the full IRI for the form of the gesture
    gesture_form_uri = gesture_uri + "_Form"
    # Rebuilt the full URI for the meaning of the gesture
    gesture_meaning_uri = gesture_uri + "_Meaning"
    # Rebuilt the full URI for metadata
    metadata_uri = gesture_uri + "_MD"

    # Identify language
    language = get_label_or_iri(g.value(gesture_uri, lg.partOfLanguage), g, ont)

    # Identify triples for form
    gesture = []
    for pred, obj in g.predicate_objects(subject=gesture_form_uri):
        if pred.startswith(str(RDF)) and pred[len(str(RDF))] == "_":  # Check for rdf:_n
            pass
        else:
            gesture.append({
                'synsem': "syn",
                'property': get_label_or_iri(pred, g, ont),
                'property_definition': get_definition(pred, g, ont),
                'object': get_label_or_iri(obj, g, ont),
                'object_definition': get_definition(obj, g, ont),
            })

    # Identify triples for meaning/function
    for pred, obj in g.predicate_objects(subject=gesture_meaning_uri):
        gesture.append({
            'synsem': "sem",
            'property': get_label_or_iri(pred, g, ont),
            'property_definition': get_definition(pred, g, ont),
            'object': get_label_or_iri(obj, g, ont),
            'object_definition': get_definition(obj, g, ont),
        })
    gesture[:] = [item for item in gesture if item['property'] != "type"]

    # Check if the gesture construction contains phases & collect the triples
    phase_names, phase_table = identify_phase_triples(gesture_form_uri)

    # Collect links (elementOf)
    list_of_links = []
    for uri in g.objects(subject=gesture_uri, predicate=links.elementOf):
        object_value = get_label_or_iri(uri, g, ont)
        for title in g.objects(subject=uri, predicate=rcxn.hasTitle):
            lang_uri = g.value(subject=uri, predicate=lg.partOfLanguage)
            list_of_links.append({
                'property': get_label_or_iri(links.elementOf, g, ont),
                'property_definition': get_definition(links.elementOf, g, ont),
                'object': get_label_or_iri(title, g, ont),
                'href': object_value,
                'lang': get_label_or_iri(lang_uri, g, ont),
            })

    # Collect triples for research question and findings
    research = []
    for finding in g.subjects(RDF.type, rsrch.Finding):
        # Check for the triple with form (X, rsrch:basedOn, entry_uri)
        if (finding, rsrch.basedOn, gesture_uri) in g:
            # Get the rdfs:label for this finding
            finding_labels = g.objects(finding, RDFS.label)
            for finding_label in finding_labels:
                research.append({
                    'property': 'Findings',
                    'property_definition': get_definition(rsrch.Finding, g, ont),
                    'object': str(finding_label),
                })
            # Next, query all URIs that correspond to this finding
            for project in g.subjects(rsrch.hasFindings, finding):
                project_names = g.objects(project, rsrch.projectName)
                for project_name in project_names:
                    research.append({
                        'property': 'Research Question',
                        'property_definition': get_definition(rsrch.Project, g, ont),
                        'object': str(project_name)
                    })
    # Sorting the list so that 'Research Question' comes before 'Findings'
    research.sort(key=lambda x: x['property'], reverse=True)

    # Collect triples for metadata
    metadata = []
    for predicate, obj in g.predicate_objects(subject=metadata_uri):
        if str(predicate) == "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#annotator":
            given = g.value(subject=obj, predicate=FOAF.givenName)
            family = g.value(subject=obj, predicate=FOAF.familyName)
            homepage = g.value(subject=obj, predicate=FOAF.homepage)
            metadata.append({
                'property': get_label_or_iri(predicate, g, ont),
                'property_definition': get_definition(predicate, g, ont),
                'given': get_label_or_iri(given, g, ont),
                'family': get_label_or_iri(family, g, ont),
                'homepage': get_label_or_iri(homepage, g, ont),
            })
        elif str(predicate) != "http://www.w3.org/1999/02/22-rdf-syntax-ns#type":
            metadata.append({
                'property': get_label_or_iri(predicate, g, ont),
                'property_definition': get_definition(predicate, g, ont),
                'object': get_label_or_iri(obj, g, ont),
            })
    metadata[:] = [item for item in metadata if item['property'] != "References"]  # resources are delt with separately (see below "collect references")

    # Fetch the title to display
    title = g.value(gesture_uri, rcxn.hasTitle)

    return render_template("app_entries/gest_construction.html",
                           title=title,
                           language=language,
                           gesture=gesture,
                           links = list_of_links,
                           phase_names=phase_names,
                           phase_table=phase_table,
                           metadata=metadata,
                           research=research)

###################################################
### CONSTRUCTION ENTRIES: DOWNLOAD RDF GRAPH
###################################################

@app_entries_blueprint.route('/construction/<path:uri>/submit', methods=['POST'])
def download_subgraph(uri):
    # Rebuild the full URI for the construction
    construction = uri.replace("submit", "")
    entry_uri = URIRef("http://example.org/cx/" + construction)
    entry_metadata = URIRef("http://example.org/cx/" + construction + "_MD")

    # Define the namespaces for a subgraph
    subgraph = Graph()
    cx = Namespace("http://example.org/cx/")
    subgraph.bind("cx", cx)
    dc = Namespace("http://purl.org/dc/elements/1.1/")
    subgraph.bind("dc", dc)
    olia = Namespace("http://purl.org/olia/olia.owl#")
    subgraph.bind("olia", olia)
    rcxn = Namespace("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rcxn#")
    subgraph.bind("rcxn", rcxn)
    rsrch = Namespace("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rsrch#")
    subgraph.bind("rsrch", rsrch)
    lg = Namespace("https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/lg#")
    subgraph.bind("lg", lg)
    rd = Namespace("http://example.org/rd/")  # TODO: is this really the name?
    subgraph.bind("rd", rd)
    rdata = Namespace(
        "https://bdlweb.phil.uni-erlangen.de/RCxn/ontologies/rdata#")  # TODO: is this really the name? create ontology
    subgraph.bind("rdata", rdata)

    # Extract the subgraph
    for s, p, o in g:
        # Check if the subject starts with the uri of the construction (for all slots, etc.)
        if isinstance(s, URIRef) and str(s).startswith(entry_uri):
            subgraph.add((s, p, o))

    # Identify references and ad them to the graph
    for collection in g.objects(entry_metadata, DCTERMS.references):
        for reference in g.objects(collection, cx.hasLiterature):
            for p, o in g.predicate_objects(reference):
                subgraph.add((reference, p, o))

    # Serialize the subgraph to a string
    ttl_data = subgraph.serialize(format='turtle')

    # Send the file as a response
    return Response(
        ttl_data,
        mimetype='text/turtle',
        headers={
            'Content-Disposition': f'attachment; filename=construction_{uri}.ttl'
        }
    )