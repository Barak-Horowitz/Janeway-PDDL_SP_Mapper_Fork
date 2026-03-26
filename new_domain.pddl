(define (domain simplified-logistics-durative)
  (:requirements :typing :durative-actions)
  
  (:types
    location truck package
  )
  
  (:predicates
    (truck-location ?t - truck ?loc - location)
    (package-location ?p - package ?loc - location)
    (in-truck ?p - package ?t - truck)
    (connected ?loc1 - location ?loc2 - location)
  )
  
  ; uncontrollable
  (:durative-action drive
    :parameters (?t - truck ?from - location ?to - location)
    :duration (and (>= ?duration 3) (<= ?duration 7))
    :condition (and 
      (at start (truck-location ?t ?from))
      (at start (connected ?from ?to))
    )
    :effect (and 
      (at start (not (truck-location ?t ?from)))
      (at end (truck-location ?t ?to))
    )
  )
  
  (:durative-action load
    :parameters (?p - package ?t - truck ?l - location)
    :duration (and (>= ?duration 1) (<= ?duration 3))
    :condition (and 
      (over all (truck-location ?t ?l))
      (at start (package-location ?p ?l))
    )
    :effect (and 
      (at start (not (package-location ?p ?l)))
      (at end (in-truck ?p ?t))
    )
  )
  
  (:durative-action unload
    :parameters (?p - package ?t - truck ?l - location)
    :duration (and (>= ?duration 1) (<= ?duration 2))
    :condition (and 
      (over all (truck-location ?t ?l))
      (at start (in-truck ?p ?t))
    )
    :effect (and 
      (at start (not (in-truck ?p ?t)))
      (at end (package-location ?p ?l))
    )
  )
)
